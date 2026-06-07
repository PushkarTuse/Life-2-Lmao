"""Normalizer: converts raw scraper payloads into canonical job records.

Applies whitespace cleanup, salary parsing (LPA/CTC/range/monthly),
stable dedup hashing, and default currency assignment.
"""
from __future__ import annotations

from app.models.jobs import CanonicalJob
from app.utils.dates import utc_now_iso
from app.utils.hashing import stable_job_hash
from app.utils.salary import parse_salary_text
from app.utils.text import normalize_multiline_text, normalize_whitespace


def normalize_job(
    *,
    run_id: str,
    role_seed: str,
    source_name: str,
    source_url: str,
    payload: dict[str, str | None],
) -> CanonicalJob:
    job_title = normalize_whitespace(payload.get("job_title") or "")
    company_name = normalize_whitespace(payload.get("company_name") or "")
    location = normalize_whitespace(payload.get("location") or "")
    job_description = normalize_multiline_text(payload.get("job_description") or "")
    salary_raw = payload.get("salary_text") or ""
    salary_text = normalize_whitespace(salary_raw)
    salary_min, salary_max, currency = parse_salary_text(salary_text)

    return CanonicalJob(
        run_id=run_id,
        role_seed=role_seed,
        job_title=job_title,
        company_name=company_name,
        job_type=payload.get("job_type"),
        employment_mode=payload.get("employment_mode"),
        location=location or None,
        experience_text=payload.get("experience_text"),
        salary_raw=salary_raw.strip() or None,
        salary_text=salary_text or None,
        salary_min=salary_min,
        salary_max=salary_max,
        currency=currency,
        date_posted=payload.get("date_posted"),
        source_name=source_name,
        source_url=source_url,
        apply_link=payload.get("apply_link"),
        job_description=job_description or None,
        matched_keywords=[],
        relevance_score=0,
        scraped_at=utc_now_iso(),
        hash_id=stable_job_hash(company_name=company_name, job_title=job_title, location=location),
    )
