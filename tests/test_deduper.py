from app.models.jobs import CanonicalJob
from app.services.deduper import dedupe_jobs


def test_deduper_prefers_higher_priority_source() -> None:
    base_payload = {
        "run_id": "run-1",
        "role_seed": "Direct Tax",
        "job_title": "Direct Tax Executive",
        "company_name": "ABC LLP",
        "location": "Mumbai",
        "source_url": "https://example.com/jobs/1",
        "scraped_at": "2026-04-28T00:00:00+00:00",
        "hash_id": "same",
    }
    jobs = [
        CanonicalJob(source_name="generic_bs4", job_description=None, **base_payload),
        CanonicalJob(source_name="workday", job_description="Richer description", **base_payload),
    ]

    deduped = dedupe_jobs(jobs)
    assert len(deduped) == 1
    assert deduped[0].source_name == "workday"
