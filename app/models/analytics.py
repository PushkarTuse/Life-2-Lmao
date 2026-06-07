from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

ANALYTICS_EVENT_TYPES = {
    "page_view",
    "session_start",
    "session_heartbeat",
    "session_end",
    "domain_selected",
    "role_selected",
    "curation_started",
    "run_status_checked",
    "curation_completed",
    "curation_degraded",
    "curation_failed",
    "excel_download_clicked",
    "feedback_email_clicked",
}


class AnalyticsEventRequest(BaseModel):
    visitor_id: str = Field(min_length=3, max_length=128)
    session_id: str = Field(min_length=3, max_length=128)
    event_type: str
    occurred_at: str | None = None
    page: str | None = None
    domain: str | None = None
    role: str | None = None
    run_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        normalized = value.strip()
        if normalized not in ANALYTICS_EVENT_TYPES:
            raise ValueError(f"Unsupported analytics event: {value}")
        return normalized

    @model_validator(mode="after")
    def validate_metadata_size(self) -> "AnalyticsEventRequest":
        raw = json.dumps(self.metadata, ensure_ascii=False)
        if len(raw.encode("utf-8")) > 2048:
            raise ValueError("Analytics metadata exceeds 2 KB")
        return self
