from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.config import get_settings
from app.deps import (
    get_analytics_repository,
    get_auth_service,
    get_client_ip,
    get_current_user,
    get_geoip_service,
    get_rate_limiter,
    require_allowed_origin,
    require_json_request,
)
from app.models.auth import AuthConfigResponse, AuthStatusResponse, GoogleAuthRequest

router = APIRouter(prefix="/auth")


@router.get("/config", response_model=AuthConfigResponse)
def auth_config() -> AuthConfigResponse:
    settings = get_settings()
    auth_service = get_auth_service()
    return AuthConfigResponse(
        google_client_id=settings.google_client_id if auth_service.auth_configured() else "",
        analytics_enabled=settings.analytics_enabled,
        analytics_heartbeat_seconds=settings.analytics_heartbeat_seconds,
        auth_required_for_curation=True,
    )


@router.post("/google", response_model=AuthStatusResponse)
def auth_google(payload: GoogleAuthRequest, request: Request, response: Response) -> AuthStatusResponse:
    require_allowed_origin(request)
    require_json_request(request)

    limiter = get_rate_limiter()
    client_ip = get_client_ip(request) or "unknown"
    allowed, retry_after = limiter.check(f"auth:{client_ip}", limit=10, window_seconds=60)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many sign-in attempts. Retry in {retry_after}s.",
        )

    auth_service = get_auth_service()
    if not auth_service.auth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not fully configured on the backend",
        )
    try:
        identity = auth_service.verify_google_credential(payload.credential)
    except Exception as exc:  # pragma: no cover - external verification
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Google sign-in failed: {exc}") from exc

    analytics_repository = get_analytics_repository()
    user = analytics_repository.upsert_user(
        google_sub=identity.google_sub,
        email=identity.email,
        email_verified=identity.email_verified,
        display_name=identity.display_name,
    )
    auth_service.issue_auth_cookie(response, user.user_id)

    if payload.visitor_id and payload.session_id:
        geo = get_geoip_service().lookup(client_ip)
        analytics_repository.upsert_visitor(
            payload.visitor_id,
            user_id=user.user_id,
            country=geo.country,
            region=geo.region,
            city=geo.city,
            increment_visit=False,
        )
        analytics_repository.start_or_touch_session(
            payload.session_id,
            payload.visitor_id,
            user_id=user.user_id,
            page="/",
            country=geo.country,
            region=geo.region,
            city=geo.city,
        )
        analytics_repository.link_identity(payload.visitor_id, payload.session_id, user.user_id)

    return AuthStatusResponse(user=user, auth_required_for_curation=True)


@router.get("/me", response_model=AuthStatusResponse)
def auth_me(request: Request) -> AuthStatusResponse:
    user = get_current_user(request)
    if user is not None:
        get_analytics_repository().touch_user(user.user_id)
    return AuthStatusResponse(user=user, auth_required_for_curation=True)


@router.post("/logout")
def auth_logout(request: Request, response: Response) -> dict[str, bool]:
    require_allowed_origin(request)
    get_auth_service().clear_auth_cookie(response)
    return {"ok": True}
