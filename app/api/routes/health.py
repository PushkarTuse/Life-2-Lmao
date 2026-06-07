from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.deps import get_auth_service

router = APIRouter()


@router.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/readiness")
def readiness() -> dict[str, object]:
    settings = get_settings()
    auth_service = get_auth_service()
    return {
        "status": "ok",
        "environment": settings.environment,
        "base_url": settings.base_url,
        "auth_configured": auth_service.auth_configured(),
        "google_client_configured": bool(settings.google_client_id),
        "auth_cookie_secret_configured": bool(
            settings.auth_cookie_secret
            and settings.auth_cookie_secret != auth_service.DEFAULT_COOKIE_SECRET
            and len(settings.auth_cookie_secret) >= 32
        ),
        "analytics_enabled": settings.analytics_enabled,
        "admin_configured": bool(settings.admin_token),
        "geoip_enabled": settings.geoip_provider == "ipinfo_lite" and bool(settings.geoip_token),
        "allowed_origins": list(settings.frontend_origins),
        "email_enabled": settings.email_enabled,
    }
