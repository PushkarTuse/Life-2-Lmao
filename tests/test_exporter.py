from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pandas as pd

from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.services.exporter import write_workbook


def _make_job(**overrides: object) -> CanonicalJob:
    defaults = {
        "run_id": "test-run",
        "role_seed": "Backend Engineer",
        "job_title": "Backend Engineer",
        "company_name": "Example Tech",
        "source_name": "linkedin_public",
        "source_url": "https://example.com/job/1",
        "apply_link": "https://example.com/job/1",
        "job_description": "Java Spring Boot backend engineer role.",
        "date_posted": datetime.now(UTC).isoformat(),
        "scraped_at": datetime.now(UTC).isoformat(),
        "hash_id": "job-1",
    }
    defaults.update(overrides)
    return CanonicalJob(**defaults)


def test_exporter_includes_domain_and_time_window_metadata() -> None:
    export_dir = Path("data") / "test-exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    request = RunCreateRequest(
        domain="Software Engineering",
        roles=["Backend Engineer"],
        listing_time_limit_hours=6,
        output_basename=f"test-export-{uuid4().hex}",
    )
    jobs = [_make_job(relevance_score=88)]
    workbook_path = write_workbook(
        run_id="run-123",
        request=request,
        jobs_final=jobs,
        jobs_raw=jobs,
        errors_rows=[],
        export_dir=export_dir,
        shortage_flag=True,
        linkedin_status_counts={"200": 4},
        live_linkedin_urls_tested=["https://www.linkedin.com/jobs/search/?keywords=backend"],
    )

    try:
        with pd.ExcelFile(workbook_path) as workbook:
            final_sheet = pd.read_excel(workbook, sheet_name="jobs_final")
            role_mapping_sheet = pd.read_excel(workbook, sheet_name="role_mapping")
            summary_sheet = pd.read_excel(workbook, sheet_name="run_summary")

        assert "Domain" in final_sheet.columns
        assert final_sheet.loc[0, "Domain"] == "Software Engineering"
        assert "domain" in role_mapping_sheet.columns
        assert "tags" in role_mapping_sheet.columns
        assert role_mapping_sheet.loc[0, "domain"] == "Software Engineering"

        summary_metrics = dict(zip(summary_sheet["metric"], summary_sheet["value"]))
        assert summary_metrics["selected_domain"] == "Software Engineering"
        assert int(summary_metrics["listing_time_limit_hours"]) == 6
        assert int(summary_metrics["priority_freshness_seconds"]) == 7200
    finally:
        workbook_path.unlink(missing_ok=True)
