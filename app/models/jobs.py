"""Canonical job record used across scraping, scoring, storage, and export.

Fields cover the full lifecycle from raw extraction through normalization,
salary parsing, scoring, and final workbook output.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class CanonicalJob(BaseModel):
    run_id: str
    role_seed: str
    job_title: str
    company_name: str
    job_type: str | None = None
    employment_mode: str | None = None
    location: str | None = None
    experience_text: str | None = None
    salary_raw: str | None = None
    salary_text: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str = "INR"
    date_posted: str | None = None
    source_name: str
    source_url: str
    apply_link: str | None = None
    job_description: str | None = None
    matched_keywords: list[str] = Field(default_factory=list)
    relevance_score: int = 0
    scraped_at: str
    hash_id: str
