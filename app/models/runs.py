from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.taxonomy import (
    DEFAULT_REQUEST_DOMAIN,
    DEFAULT_LISTING_TIME_LIMIT_HOURS,
    derive_days_back,
    derive_freshness_seconds,
    derive_priority_freshness_seconds,
    normalize_domain,
    normalize_listing_time_limit_hours,
)


class RunCreateRequest(BaseModel):
    domain: str = DEFAULT_REQUEST_DOMAIN
    roles: list[str] = Field(min_length=1)
    locations: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    keywords_include: list[str] = Field(default_factory=list)
    keywords_exclude: list[str] = Field(default_factory=list)
    company_include: list[str] = Field(default_factory=list)
    company_exclude: list[str] = Field(default_factory=list)
    source_include: list[str] = Field(default_factory=list)
    source_exclude: list[str] = Field(default_factory=list)
    listing_time_limit_hours: int = DEFAULT_LISTING_TIME_LIMIT_HOURS
    days_back: int = 1
    freshness_seconds: int = 86400
    priority_freshness_seconds: int = 7200
    max_jobs_per_role: int = 50
    salary_required: bool = False
    output_basename: str | None = None
    visitor_id: str | None = None
    session_id: str | None = None

    @field_validator("domain", mode="before")
    @classmethod
    def validate_domain(cls, value: str | None) -> str:
        try:
            return normalize_domain(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("listing_time_limit_hours", mode="before")
    @classmethod
    def validate_listing_time_limit_hours(cls, value: int | str | None) -> int:
        return normalize_listing_time_limit_hours(value)

    @model_validator(mode="after")
    def sync_time_filters(self) -> "RunCreateRequest":
        hours = self._resolve_listing_time_limit_hours()
        self.listing_time_limit_hours = hours
        self.freshness_seconds = derive_freshness_seconds(hours)
        self.priority_freshness_seconds = derive_priority_freshness_seconds(hours)
        self.days_back = derive_days_back(hours)
        return self

    def _resolve_listing_time_limit_hours(self) -> int:
        if "listing_time_limit_hours" in self.model_fields_set:
            return normalize_listing_time_limit_hours(self.listing_time_limit_hours)

        if "freshness_seconds" in self.model_fields_set:
            seconds_to_hours = {
                3600: 1,
                21600: 6,
                86400: 24,
                259200: 72,
            }
            mapped = seconds_to_hours.get(self.freshness_seconds)
            if mapped is not None:
                return mapped

        return DEFAULT_LISTING_TIME_LIMIT_HOURS


class RunRecord(BaseModel):
    run_id: str
    status: str
    phase: str = "queued"
    progress_percent: int = 0
    current_role: str | None = None
    jobs_found: int = 0
    urls_visited: int = 0
    export_path: str | None = None
    error_message: str | None = None
    started_at: str
    completed_at: str | None = None
