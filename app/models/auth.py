from __future__ import annotations

from pydantic import BaseModel


class GoogleAuthRequest(BaseModel):
    credential: str
    visitor_id: str | None = None
    session_id: str | None = None


class AuthUser(BaseModel):
    user_id: str
    email: str
    display_name: str | None = None
    email_verified: bool = False
    first_seen_at: str
    last_seen_at: str


class AuthStatusResponse(BaseModel):
    user: AuthUser | None = None
    auth_required_for_curation: bool = True


class AuthConfigResponse(BaseModel):
    google_client_id: str
    analytics_enabled: bool
    analytics_heartbeat_seconds: int
    auth_required_for_curation: bool = True
