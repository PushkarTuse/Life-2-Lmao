from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.db.repositories import AnalyticsRepository, RunRepository
from app.db.sqlite import init_db
from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.scrapers.base import ScrapeError, ScrapeProgress, ScrapeResult
from app.services.orchestrator import RunOrchestrator
from app.utils.dates import utc_now_iso


class StubScraper:
    def __init__(self, result: ScrapeResult) -> None:
        self.result = result

    def search(
        self,
        *,
        role_seed: str,
        queries: list[str],
        request: RunCreateRequest,
        progress_callback=None,
    ) -> ScrapeResult:
        if progress_callback is not None:
            progress_callback(
                ScrapeProgress(
                    phase="detail_fetch",
                    jobs_found=len(self.result.jobs),
                    urls_visited=self.result.urls_visited,
                    query_index=1,
                    total_queries=1,
                )
            )
        return self.result


def _make_settings() -> Settings:
    data_dir = Path("data") / "test-runs" / str(uuid4())
    export_dir = data_dir / "exports"
    log_dir = data_dir / "logs"
    snapshot_dir = data_dir / "snapshots"
    run_dir = data_dir / "runs"
    for path in (data_dir, export_dir, log_dir, snapshot_dir, run_dir):
        path.mkdir(parents=True, exist_ok=True)
    return Settings(
        app_name="test",
        environment="test",
        base_url="http://127.0.0.1:8000",
        database_path=data_dir / "runs.db",
        frontend_dir=Path("frontend"),
        export_dir=export_dir,
        log_dir=log_dir,
        snapshot_dir=snapshot_dir,
        run_dir=run_dir,
        playwright_headless=True,
        default_days_back=1,
        max_detail_pages_per_source=100,
        frontend_origins=(),
        email_enabled=False,
    )


def _make_job(index: int) -> CanonicalJob:
    return CanonicalJob(
        run_id="pending",
        role_seed="Direct Tax",
        job_title=f"Direct Tax Associate {index}",
        company_name=f"Company {index}",
        location="Mumbai",
        source_name="linkedin_public",
        source_url=f"https://example.com/jobs/{index}",
        apply_link=f"https://example.com/jobs/{index}",
        job_description="Direct tax role with GST exposure",
        date_posted=utc_now_iso(),
        scraped_at=utc_now_iso(),
        hash_id=f"hash-{index}",
    )


def test_run_marked_failed_when_zero_jobs_and_errors(monkeypatch) -> None:
    settings = _make_settings()
    init_db(settings.database_path)
    repository = RunRepository(settings.database_path)
    analytics_repository = AnalyticsRepository(settings.database_path)
    orchestrator = RunOrchestrator(
        settings=settings,
        repository=repository,
        analytics_repository=analytics_repository,
    )
    request = RunCreateRequest(roles=["Direct Tax"], max_jobs_per_role=50)
    run = orchestrator.create_run(request, user_id=None)

    result = ScrapeResult(
        jobs=[],
        errors=[
            ScrapeError(
                source_name="linkedin_public",
                stage="listing_fetch",
                error_type="ProxyError",
                message="proxy failed",
                url="https://www.linkedin.com/jobs/search",
            )
        ],
        status_counts={"proxy_error": 1},
        tested_urls=["https://www.linkedin.com/jobs/search/?keywords=Direct+Tax"],
    )
    monkeypatch.setattr("app.services.orchestrator.build_scraper_registry", lambda: {"linkedin_public": StubScraper(result)})

    orchestrator.execute_run(run.run_id, request)
    record = repository.get_run(run.run_id)

    assert record is not None
    assert record.status == "failed"
    assert record.phase == "failed"
    assert record.progress_percent == 100
    assert record.jobs_found == 0
    assert record.export_path is not None


def test_run_marked_degraded_when_job_count_below_50(monkeypatch) -> None:
    settings = _make_settings()
    init_db(settings.database_path)
    repository = RunRepository(settings.database_path)
    analytics_repository = AnalyticsRepository(settings.database_path)
    orchestrator = RunOrchestrator(
        settings=settings,
        repository=repository,
        analytics_repository=analytics_repository,
    )
    request = RunCreateRequest(roles=["CA Fresher"], max_jobs_per_role=50, listing_time_limit_hours=72)
    run = orchestrator.create_run(request, user_id=None)

    result = ScrapeResult(
        jobs=[_make_job(index) for index in range(15)],
        errors=[],
        status_counts={"200": 15},
        tested_urls=["https://www.linkedin.com/jobs/search/?keywords=CA+Fresher"],
    )
    monkeypatch.setattr("app.services.orchestrator.build_scraper_registry", lambda: {"linkedin_public": StubScraper(result)})

    orchestrator.execute_run(run.run_id, request)
    record = repository.get_run(run.run_id)

    assert record is not None
    assert record.status == "degraded"
    assert record.phase == "degraded"
    assert record.progress_percent == 100
    assert record.jobs_found == 15
    assert record.error_message is not None
    assert "Only 15 jobs found in 72h" in record.error_message


def test_run_marked_completed_when_job_count_reaches_50(monkeypatch) -> None:
    settings = _make_settings()
    init_db(settings.database_path)
    repository = RunRepository(settings.database_path)
    analytics_repository = AnalyticsRepository(settings.database_path)
    orchestrator = RunOrchestrator(
        settings=settings,
        repository=repository,
        analytics_repository=analytics_repository,
    )
    request = RunCreateRequest(roles=["Direct Tax"], max_jobs_per_role=50)
    run = orchestrator.create_run(request, user_id=None)

    result = ScrapeResult(
        jobs=[_make_job(index) for index in range(50)],
        errors=[],
        status_counts={"200": 80},
        tested_urls=["https://www.linkedin.com/jobs/search/?keywords=Direct+Tax"],
    )
    monkeypatch.setattr("app.services.orchestrator.build_scraper_registry", lambda: {"linkedin_public": StubScraper(result)})

    orchestrator.execute_run(run.run_id, request)
    record = repository.get_run(run.run_id)

    assert record is not None
    assert record.status == "completed"
    assert record.phase == "completed"
    assert record.progress_percent == 100
    assert record.jobs_found == 50
    assert record.error_message is None
