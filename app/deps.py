from __future__ import annotations

from functools import lru_cache

from fastapi import Header, HTTPException, Request, status

from app.config import get_settings
from app.db.repositories import AnalyticsRepository, RunRepository
from app.models.auth import AuthUser
from app.services.auth import AuthService
from app.services.geoip import GeoIpService
from app.services.orchestrator import RunOrchestrator
from app.services.rate_limit import MemoryRateLimiter


@lru_cache(maxsize=1)
def get_run_repository() -> RunRepository:
    settings = get_settings()
    return RunRepository(settings.database_path)


@lru_cache(maxsize=1)
def get_analytics_repository() -> AnalyticsRepository:
    settings = get_settings()
    return AnalyticsRepository(settings.database_path)


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    return AuthService(get_settings())


@lru_cache(maxsize=1)
def get_geoip_service() -> GeoIpService:
    return GeoIpService(get_settings())


@lru_cache(maxsize=1)
def get_rate_limiter() -> MemoryRateLimiter:
    return MemoryRateLimiter()


@lru_cache(maxsize=1)
def get_orchestrator() -> RunOrchestrator:
    settings = get_settings()
    return RunOrchestrator(
        settings=settings,
        repository=get_run_repository(),
        analytics_repository=get_analytics_repository(),
    )


def require_allowed_origin(request: Request) -> None:
    settings = get_settings()
    origin = request.headers.get("origin")
    if not origin:
        return
    if origin not in settings.frontend_origins:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin not allowed")


def require_json_request(request: Request) -> None:
    content_type = request.headers.get("content-type", "")
    if not content_type.lower().startswith("application/json"):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Expected JSON request body")


def get_current_user(request: Request) -> AuthUser | None:
    auth_service = get_auth_service()
    analytics_repository = get_analytics_repository()
    token = request.cookies.get(auth_service.cookie_name)
    user_id = auth_service.read_user_id(token)
    if not user_id:
        return None
    return analytics_repository.get_user_by_id(user_id)


def require_current_user(request: Request) -> AuthUser:
    user = get_current_user(request)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google sign-in required")
    return user


def require_admin_token(authorization: str | None = Header(default=None)) -> str:
    settings = get_settings()
    if not settings.admin_token:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Admin token is not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing admin bearer token")
    token = authorization[len("Bearer ") :].strip()
    if token != settings.admin_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid admin token")
    return token


def get_client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        first_hop = forwarded_for.split(",")[0].strip()
        if first_hop:
            return first_hop
    return request.client.host if request.client else None
