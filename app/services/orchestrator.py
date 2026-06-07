"""Run orchestrator: scrape, score, export, and finalize honest run status."""
from __future__ import annotations

import logging
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.db.repositories import AnalyticsRepository, RunRepository
from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest, RunRecord
from app.scrapers.base import ScrapeProgress
from app.scrapers.registry import build_scraper_registry
from app.services.deduper import dedupe_jobs
from app.services.exporter import write_workbook
from app.services.mailer import send_workbook_email
from app.services.query_builder import build_queries
from app.services.scorer import score_job
from app.utils.dates import utc_now_iso

logger = logging.getLogger(__name__)

SCRAPE_PROGRESS_START = 15
SCRAPE_PROGRESS_END = 78
DEDUPE_PROGRESS = 84
SCORING_PROGRESS = 90
EXPORT_PROGRESS = 96


class RunOrchestrator:
    def __init__(
        self,
        *,
        settings: Settings,
        repository: RunRepository,
        analytics_repository: AnalyticsRepository,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.analytics_repository = analytics_repository

    def create_run(self, request: RunCreateRequest, *, user_id: str | None) -> RunRecord:
        run = RunRecord(
            run_id=str(uuid4()),
            status="queued",
            phase="queued",
            progress_percent=0,
            current_role=None,
            jobs_found=0,
            urls_visited=0,
            export_path=None,
            error_message=None,
            started_at=utc_now_iso(),
            completed_at=None,
        )
        return self.repository.create_run(run, request, user_id=user_id)

    def get_run(self, run_id: str) -> RunRecord | None:
        return self.repository.get_run(run_id)

    def execute_run(self, run_id: str, request: RunCreateRequest) -> None:
        current_role: str | None = None
        cumulative_urls_visited = 0
        cumulative_jobs_found = 0
        try:
            self.repository.update_run_progress(
                run_id,
                status="running",
                phase="starting",
                progress_percent=2,
                jobs_found=0,
                urls_visited=0,
            )
            queries_by_role = build_queries(
                domain=request.domain,
                roles=request.roles,
                locations=request.locations,
                keywords_include=request.keywords_include,
            )
            self.repository.update_run_progress(
                run_id,
                status="running",
                phase="building_queries",
                progress_percent=10,
                jobs_found=0,
                urls_visited=0,
            )
            selected_scrapers = self._select_scrapers(request)
            registry = build_scraper_registry()
            total_searches = max(1, len(queries_by_role) * max(1, len(selected_scrapers)))
            completed_searches = 0

            collected_jobs: list[CanonicalJob] = []
            linkedin_status_counts: dict[str, int] = {}
            live_linkedin_urls_tested: list[str] = []
            last_progress_signature: tuple[str, int, str | None, int, int] | None = None

            def publish_scrape_progress(role_seed: str, progress: ScrapeProgress) -> None:
                nonlocal last_progress_signature
                query_ratio = 0.0
                if progress.total_queries and progress.query_index:
                    query_ratio = min(1.0, progress.query_index / progress.total_queries)
                overall_ratio = min(1.0, (completed_searches + query_ratio) / total_searches)
                progress_percent = SCRAPE_PROGRESS_START + int(
                    overall_ratio * (SCRAPE_PROGRESS_END - SCRAPE_PROGRESS_START)
                )
                signature = (
                    progress.phase,
                    progress_percent,
                    role_seed,
                    cumulative_jobs_found + progress.jobs_found,
                    cumulative_urls_visited + progress.urls_visited,
                )
                if signature == last_progress_signature:
                    return
                last_progress_signature = signature
                self.repository.update_run_progress(
                    run_id,
                    status="running",
                    phase=progress.phase,
                    progress_percent=progress_percent,
                    current_role=role_seed,
                    jobs_found=cumulative_jobs_found + progress.jobs_found,
                    urls_visited=cumulative_urls_visited + progress.urls_visited,
                )

            for role_seed, queries in queries_by_role.items():
                current_role = role_seed
                for scraper_name in selected_scrapers:
                    scraper = registry[scraper_name]
                    self.repository.update_run_progress(
                        run_id,
                        status="running",
                        phase="listing_fetch",
                        progress_percent=SCRAPE_PROGRESS_START,
                        current_role=role_seed,
                        jobs_found=cumulative_jobs_found,
                        urls_visited=cumulative_urls_visited,
                    )
                    result = scraper.search(
                        role_seed=role_seed,
                        queries=queries,
                        request=request,
                        progress_callback=lambda progress, role_seed=role_seed: publish_scrape_progress(
                            role_seed,
                            progress,
                        ),
                    )
                    self._merge_status_counts(linkedin_status_counts, result.status_counts)
                    self._extend_urls(live_linkedin_urls_tested, result.tested_urls)
                    collected_jobs.extend([job.model_copy(update={"run_id": run_id}) for job in result.jobs])
                    cumulative_jobs_found = len(collected_jobs)
                    cumulative_urls_visited += result.urls_visited
                    completed_searches += 1
                    completed_ratio = min(1.0, completed_searches / total_searches)
                    self.repository.update_run_progress(
                        run_id,
                        status="running",
                        phase="detail_fetch",
                        progress_percent=SCRAPE_PROGRESS_START
                        + int(completed_ratio * (SCRAPE_PROGRESS_END - SCRAPE_PROGRESS_START)),
                        current_role=role_seed,
                        jobs_found=cumulative_jobs_found,
                        urls_visited=cumulative_urls_visited,
                    )
                    for error in result.errors:
                        self.repository.record_error(
                            run_id,
                            source_name=error.source_name,
                            stage=error.stage,
                            error_type=error.error_type,
                            message=error.message,
                            url=error.url,
                        )

            self.repository.update_run_progress(
                run_id,
                status="running",
                phase="dedupe",
                progress_percent=DEDUPE_PROGRESS,
                current_role=current_role,
                jobs_found=cumulative_jobs_found,
                urls_visited=cumulative_urls_visited,
            )
            jobs_raw = dedupe_jobs(collected_jobs)
            self.repository.update_run_progress(
                run_id,
                status="running",
                phase="scoring",
                progress_percent=SCORING_PROGRESS,
                current_role=current_role,
                jobs_found=len(jobs_raw),
                urls_visited=cumulative_urls_visited,
            )
            jobs_final = self._score_and_sort(request, jobs_raw)
            self.repository.record_jobs(run_id, jobs_final)

            runtime_error_count = self.repository.count_errors(run_id)
            shortage_flag = len(jobs_final) < 50
            if shortage_flag:
                self.repository.record_error(
                    run_id,
                    source_name="system",
                    stage="volume",
                    error_type="Shortage",
                    message=(
                        f"Only {len(jobs_final)} jobs found in "
                        f"{self._format_window_label(request.listing_time_limit_hours)} "
                        f"for roles: {', '.join(request.roles)}"
                    ),
                    url=None,
                )

            terminal_status, status_message = self._determine_terminal_status(
                job_count=len(jobs_final),
                runtime_error_count=runtime_error_count,
                roles=request.roles,
                listing_time_limit_hours=request.listing_time_limit_hours,
            )
            errors_rows = self.repository.list_errors(run_id)
            self.repository.update_run_progress(
                run_id,
                status="running",
                phase="exporting",
                progress_percent=EXPORT_PROGRESS,
                current_role=current_role,
                jobs_found=len(jobs_final),
                urls_visited=cumulative_urls_visited,
            )

            export_path = write_workbook(
                run_id=run_id,
                request=request,
                jobs_final=jobs_final,
                jobs_raw=jobs_raw,
                errors_rows=errors_rows,
                export_dir=self.settings.export_dir,
                shortage_flag=shortage_flag,
                linkedin_status_counts=linkedin_status_counts,
                live_linkedin_urls_tested=live_linkedin_urls_tested,
            )

            logger.info(
                "Run %s exported raw=%d final=%d to %s with status_counts=%s",
                run_id,
                len(jobs_raw),
                len(jobs_final),
                export_path,
                linkedin_status_counts,
            )

            self._send_notification(
                run_id=run_id,
                export_path=export_path,
                jobs=jobs_final,
                request=request,
            )

            self.repository.update_run(
                run_id,
                status=terminal_status,
                export_path=str(export_path),
                error_message=status_message,
                completed_at=utc_now_iso(),
            )
            self.repository.update_run_progress(
                run_id,
                status=terminal_status,
                phase=terminal_status,
                progress_percent=100,
                current_role=current_role,
                    jobs_found=len(jobs_final),
                    urls_visited=cumulative_urls_visited,
                )
            self._record_terminal_event(
                run_id=run_id,
                request=request,
                event_type=(
                    "curation_completed" if terminal_status == "completed" else "curation_degraded"
                ),
                metadata={"job_count": len(jobs_final)},
            )
        except Exception as exc:  # pragma: no cover - keep run status accurate.
            logger.exception("Run failed: %s", run_id)
            self.repository.update_run(
                run_id,
                status="failed",
                error_message=str(exc),
                completed_at=utc_now_iso(),
            )
            self.repository.update_run_progress(
                run_id,
                status="failed",
                phase="failed",
                progress_percent=100,
                current_role=current_role,
                jobs_found=cumulative_jobs_found,
                urls_visited=cumulative_urls_visited,
            )
            self._record_terminal_event(
                run_id=run_id,
                request=request,
                event_type="curation_failed",
                metadata={"error_message": str(exc)},
            )

    def _select_scrapers(self, request: RunCreateRequest) -> list[str]:
        defaults = ["linkedin_public"]
        chosen = request.source_include if request.source_include else defaults
        return [name for name in chosen if name not in request.source_exclude]

    def _score_and_sort(
        self,
        request: RunCreateRequest,
        jobs: list[CanonicalJob],
    ) -> list[CanonicalJob]:
        scored = [
            job.model_copy(update={"relevance_score": score_job(job=job, request=request)})
            for job in jobs
        ]
        return sorted(
            scored,
            key=lambda item: (item.relevance_score, item.salary_max or 0, item.date_posted or ""),
            reverse=True,
        )

    def _send_notification(
        self,
        *,
        run_id: str,
        export_path: Path,
        jobs: list[CanonicalJob],
        request: RunCreateRequest,
    ) -> None:
        try:
            salary_jobs = sum(1 for job in jobs if job.salary_text)
            seen_companies: list[str] = []
            for job in jobs[:20]:
                if job.company_name and job.company_name not in seen_companies:
                    seen_companies.append(job.company_name)

            send_workbook_email(
                settings=self.settings,
                run_id=run_id,
                export_path=export_path,
                total_jobs=len(jobs),
                salary_jobs=salary_jobs,
                top_companies=seen_companies[:10],
                roles=request.roles,
            )
        except Exception as exc:  # pragma: no cover
            logger.error("Email notification failed for run %s: %s", run_id, exc)

    def _determine_terminal_status(
        self,
        *,
        job_count: int,
        runtime_error_count: int,
        roles: list[str],
        listing_time_limit_hours: int,
    ) -> tuple[str, str | None]:
        roles_label = ", ".join(roles)
        window_label = self._format_window_label(listing_time_limit_hours)
        if job_count == 0 and runtime_error_count > 0:
            return ("failed", f"0 jobs found with {runtime_error_count} scrape errors for roles: {roles_label}")
        if 0 < job_count < 50:
            return ("degraded", f"Only {job_count} jobs found in {window_label} for roles: {roles_label}")
        if job_count > 0 and runtime_error_count >= max(10, job_count):
            return ("degraded", f"{runtime_error_count} scrape errors recorded for {job_count} jobs")
        if job_count >= 50:
            return ("completed", None)
        return ("degraded", f"Only {job_count} jobs found in {window_label} for roles: {roles_label}")

    def _merge_status_counts(self, destination: dict[str, int], source: dict[str, int]) -> None:
        for key, value in source.items():
            destination[key] = destination.get(key, 0) + value

    def _extend_urls(self, destination: list[str], urls: list[str]) -> None:
        for url in urls:
            if url not in destination:
                destination.append(url)

    def _record_terminal_event(
        self,
        *,
        run_id: str,
        request: RunCreateRequest,
        event_type: str,
        metadata: dict[str, object] | None = None,
    ) -> None:
        if not self.settings.analytics_enabled:
            return
        context = self.repository.get_run_context(run_id)
        if context is None:
            return
        visitor_id = request.visitor_id or str(context.get("visitor_id") or "")
        session_id = request.session_id or str(context.get("session_id") or "")
        user_id = str(context.get("user_id") or "") or None
        if not visitor_id or not session_id:
            return
        self.analytics_repository.record_event(
            visitor_id=visitor_id,
            session_id=session_id,
            user_id=user_id,
            event_type=event_type,
            page="/",
            domain=request.domain,
            role=request.roles[0] if request.roles else None,
            run_id=run_id,
            metadata={
                "listing_time_limit_hours": request.listing_time_limit_hours,
                **(metadata or {}),
            },
        )

    def _format_window_label(self, hours: int) -> str:
        return f"{hours}h"
