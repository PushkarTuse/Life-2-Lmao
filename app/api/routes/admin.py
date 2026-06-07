from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from app.config import get_settings
from app.deps import get_analytics_repository, require_admin_token

router = APIRouter(prefix="/admin")


@router.get("", include_in_schema=False)
def admin_page() -> FileResponse:
    settings = get_settings()
    return FileResponse(settings.frontend_dir / "admin.html")


@router.get("/analytics/summary")
def admin_summary(_: str = Depends(require_admin_token)) -> dict[str, object]:
    settings = get_settings()
    return get_analytics_repository().get_admin_summary(
        timeout_seconds=settings.analytics_heartbeat_seconds * 3
    )


@router.get("/analytics/visitors")
def admin_visitors(
    limit: int = Query(default=200, ge=1, le=500),
    _: str = Depends(require_admin_token),
) -> dict[str, object]:
    settings = get_settings()
    rows = get_analytics_repository().list_admin_visitors(
        timeout_seconds=settings.analytics_heartbeat_seconds * 3,
        limit=limit,
    )
    return {"rows": rows}


@router.get("/analytics/events")
def admin_events(
    limit: int = Query(default=200, ge=1, le=500),
    event_type: str | None = Query(default=None),
    visitor_id: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
    run_id: str | None = Query(default=None),
    _: str = Depends(require_admin_token),
) -> dict[str, object]:
    settings = get_settings()
    rows = get_analytics_repository().list_admin_events(
        timeout_seconds=settings.analytics_heartbeat_seconds * 3,
        limit=limit,
        event_type=event_type,
        visitor_id=visitor_id,
        user_id=user_id,
        run_id=run_id,
    )
    return {"rows": rows}
