"""Central settings loader with SMTP and notification config.

Creates runtime directories on startup and exposes cached app settings
including email notification configuration for post-run mailing.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(slots=True)
class Settings:
    app_name: str
    environment: str
    base_url: str
    database_path: Path
    frontend_dir: Path
    export_dir: Path
    log_dir: Path
    snapshot_dir: Path
    run_dir: Path
    playwright_headless: bool
    default_days_back: int
    max_detail_pages_per_source: int
    frontend_origins: tuple[str, ...] = field(default_factory=tuple)
    google_client_id: str = ""
    auth_cookie_secret: str = "change-me"
    auth_cookie_name: str = "life2_auth_session"
    auth_cookie_secure: bool = False
    auth_cookie_same_site: str = "lax"
    auth_session_max_age_seconds: int = 604800
    analytics_enabled: bool = True
    analytics_heartbeat_seconds: int = 30
    admin_token: str = ""
    geoip_provider: str = ""
    geoip_token: str = ""
    # SMTP / notification settings
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    notify_recipients_file: str = "configs/notify_recipients.txt"
    prestigious_companies_file: str = "configs/prestigious_companies.txt"
    email_enabled: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    data_dir = BASE_DIR / "data"
    export_dir = data_dir / "exports"
    log_dir = data_dir / "logs"
    snapshot_dir = data_dir / "snapshots"
    run_dir = data_dir / "runs"

    for path in (data_dir, export_dir, log_dir, snapshot_dir, run_dir):
        path.mkdir(parents=True, exist_ok=True)

    smtp_user = os.getenv("SMTP_USER", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    smtp_from = os.getenv("SMTP_FROM_EMAIL", smtp_user)
    email_requested = os.getenv("EMAIL_ENABLED", "false").lower() == "true"
    raw_frontend_origins = os.getenv("FRONTEND_ORIGINS", "")
    frontend_origins = tuple(
        origin.strip()
        for origin in re.split(r"[\s,]+", raw_frontend_origins)
        if origin.strip()
    )
    environment = os.getenv("APP_ENV", "local")
    cookie_secure_default = environment.lower() != "local"
    cookie_same_site_default = "none" if cookie_secure_default else "lax"

    return Settings(
        app_name=os.getenv("APP_NAME", "Life\u00b2? Job Discovery Tool"),
        environment=environment,
        base_url=os.getenv("APP_BASE_URL", "http://127.0.0.1:8000"),
        database_path=BASE_DIR / os.getenv("DATABASE_PATH", "data/runs.db"),
        frontend_dir=BASE_DIR / os.getenv("FRONTEND_DIR", "frontend"),
        export_dir=export_dir,
        log_dir=log_dir,
        snapshot_dir=snapshot_dir,
        run_dir=run_dir,
        frontend_origins=frontend_origins,
        playwright_headless=os.getenv("PLAYWRIGHT_HEADLESS", "true").lower() == "true",
        default_days_back=int(os.getenv("DEFAULT_DAYS_BACK", "1")),
        max_detail_pages_per_source=int(os.getenv("MAX_DETAIL_PAGES_PER_SOURCE", "100")),
        google_client_id=os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        auth_cookie_secret=os.getenv("AUTH_COOKIE_SECRET", "change-me").strip() or "change-me",
        auth_cookie_name=os.getenv("AUTH_COOKIE_NAME", "life2_auth_session").strip() or "life2_auth_session",
        auth_cookie_secure=os.getenv("AUTH_COOKIE_SECURE", str(cookie_secure_default)).lower() == "true",
        auth_cookie_same_site=os.getenv("AUTH_COOKIE_SAMESITE", cookie_same_site_default).strip().lower(),
        auth_session_max_age_seconds=int(os.getenv("AUTH_SESSION_MAX_AGE_SECONDS", "604800")),
        analytics_enabled=os.getenv("ANALYTICS_ENABLED", "true").lower() == "true",
        analytics_heartbeat_seconds=int(os.getenv("ANALYTICS_HEARTBEAT_SECONDS", "30")),
        admin_token=os.getenv("ADMIN_TOKEN", "").strip(),
        geoip_provider=os.getenv("GEOIP_PROVIDER", "").strip().lower(),
        geoip_token=os.getenv("GEOIP_TOKEN", "").strip(),
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        smtp_from_email=smtp_from,
        notify_recipients_file=os.getenv("NOTIFY_RECIPIENTS_FILE", "configs/notify_recipients.txt"),
        prestigious_companies_file=os.getenv(
            "PRESTIGIOUS_COMPANIES_FILE", "configs/prestigious_companies.txt"
        ),
        email_enabled=email_requested and bool(smtp_user and smtp_password),
    )
