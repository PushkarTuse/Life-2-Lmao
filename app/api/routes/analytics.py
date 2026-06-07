from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from app.config import get_settings
from app.deps import (
    get_analytics_repository,
    get_client_ip,
    get_current_user,
    get_geoip_service,
    get_rate_limiter,
    require_allowed_origin,
    require_json_request,
)
from app.models.analytics import AnalyticsEventRequest

router = APIRouter(prefix="/analytics")


@router.post("/events", status_code=202)
def ingest_event(payload: AnalyticsEventRequest, request: Request) -> dict[str, bool]:
    require_allowed_origin(request)
    require_json_request(request)

    settings = get_settings()
    if not settings.analytics_enabled:
        return {"accepted": False}

    client_ip = get_client_ip(request) or "unknown"
    limiter = get_rate_limiter()
    key = f"analytics:{payload.visitor_id}:{client_ip}"
    allowed, retry_after = limiter.check(key, limit=120, window_seconds=60)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many analytics events. Retry in {retry_after}s.",
        )

    current_user = get_current_user(request)
    user_id = current_user.user_id if current_user else None
    geo = get_geoip_service().lookup(client_ip)
    analytics_repository = get_analytics_repository()

    analytics_repository.upsert_visitor(
        payload.visitor_id,
        user_id=user_id,
        country=geo.country,
        region=geo.region,
        city=geo.city,
        increment_visit=payload.event_type == "session_start",
    )
    analytics_repository.start_or_touch_session(
        payload.session_id,
        payload.visitor_id,
        user_id=user_id,
        page=payload.page,
        country=geo.country,
        region=geo.region,
        city=geo.city,
        occurred_at=payload.occurred_at,
    )

    if payload.event_type == "session_end":
        analytics_repository.end_session(
            payload.session_id,
            exit_path=payload.page,
            occurred_at=payload.occurred_at,
        )

    analytics_repository.record_event(
        visitor_id=payload.visitor_id,
        session_id=payload.session_id,
        user_id=user_id,
        event_type=payload.event_type,
        page=payload.page,
        domain=payload.domain,
        role=payload.role,
        run_id=payload.run_id,
        metadata=payload.metadata,
        occurred_at=payload.occurred_at,
    )

    return {"accepted": True}
