from __future__ import annotations

from app.models.jobs import CanonicalJob

SOURCE_PRIORITY = {
    "greenhouse": 5,
    "lever": 5,
    "workday": 5,
    "company_careers": 4,
    "generic_bs4": 2,
    "generic_playwright": 1,
}


def dedupe_jobs(jobs: list[CanonicalJob]) -> list[CanonicalJob]:
    best_by_hash: dict[str, CanonicalJob] = {}
    for job in jobs:
        existing = best_by_hash.get(job.hash_id)
        if existing is None or _rank_job(job) > _rank_job(existing):
            best_by_hash[job.hash_id] = job
    return list(best_by_hash.values())


def _rank_job(job: CanonicalJob) -> tuple[int, int]:
    completeness = sum(
        1
        for value in (
            job.job_description,
            job.salary_text,
            job.location,
            job.experience_text,
            job.apply_link,
            job.date_posted,
        )
        if value
    )
    priority = SOURCE_PRIORITY.get(job.source_name.lower(), 0)
    return (priority, completeness)
