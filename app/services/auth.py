from __future__ import annotations

import logging
from dataclasses import dataclass

from fastapi import Response
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class GoogleIdentity:
    google_sub: str
    email: str
    email_verified: bool
    display_name: str | None


class AuthService:
    DEFAULT_COOKIE_SECRET = "change-me"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.serializer = URLSafeTimedSerializer(settings.auth_cookie_secret, salt="life2-auth")

    @property
    def cookie_name(self) -> str:
        return self.settings.auth_cookie_name

    def auth_configured(self) -> bool:
        secret = (self.settings.auth_cookie_secret or "").strip()
        return bool(
            self.settings.google_client_id
            and secret
            and secret != self.DEFAULT_COOKIE_SECRET
            and len(secret) >= 32
        )

    def verify_google_credential(self, credential: str) -> GoogleIdentity:
        if not self.auth_configured():
            raise ValueError("Google sign-in is not fully configured on the backend")
        payload = id_token.verify_oauth2_token(
            credential,
            GoogleRequest(),
            self.settings.google_client_id,
        )
        return GoogleIdentity(
            google_sub=str(payload["sub"]),
            email=str(payload["email"]),
            email_verified=bool(payload.get("email_verified", False)),
            display_name=str(payload.get("name") or "").strip() or None,
        )

    def issue_auth_cookie(self, response: Response, user_id: str) -> None:
        token = self.serializer.dumps({"uid": user_id, "v": 1})
        response.set_cookie(
            key=self.cookie_name,
            value=token,
            max_age=self.settings.auth_session_max_age_seconds,
            httponly=True,
            secure=self.settings.auth_cookie_secure,
            samesite=self.settings.auth_cookie_same_site,
            path="/",
        )

    def clear_auth_cookie(self, response: Response) -> None:
        response.delete_cookie(
            key=self.cookie_name,
            path="/",
            httponly=True,
            secure=self.settings.auth_cookie_secure,
            samesite=self.settings.auth_cookie_same_site,
        )

    def read_user_id(self, token: str | None) -> str | None:
        if not token:
            return None
        try:
            payload = self.serializer.loads(token, max_age=self.settings.auth_session_max_age_seconds)
        except SignatureExpired:
            logger.info("Auth cookie expired")
            return None
        except BadSignature:
            logger.warning("Rejected invalid auth cookie signature")
            return None

        user_id = payload.get("uid") if isinstance(payload, dict) else None
        return str(user_id) if user_id else None
