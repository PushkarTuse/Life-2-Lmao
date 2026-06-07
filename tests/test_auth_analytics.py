from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.auth import AuthUser
from app.models.runs import RunCreateRequest, RunRecord
from app.services.auth import GoogleIdentity
from app.utils.dates import utc_now_iso


def _clear_caches() -> None:
    from app.config import get_settings
    from app.deps import (
        get_analytics_repository,
        get_auth_service,
        get_geoip_service,
        get_orchestrator,
        get_rate_limiter,
        get_run_repository,
    )

    get_settings.cache_clear()
    get_run_repository.cache_clear()
    get_analytics_repository.cache_clear()
    get_auth_service.cache_clear()
    get_geoip_service.cache_clear()
    get_rate_limiter.cache_clear()
    get_orchestrator.cache_clear()


@pytest.fixture()
def configured_client(monkeypatch: pytest.MonkeyPatch):
    workspace_tmp_root = (Path("data") / "test-auth-analytics").resolve()
    workspace_tmp_root.mkdir(parents=True, exist_ok=True)
    test_dir = workspace_tmp_root / f"auth-analytics-{uuid4().hex}"
    test_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_PATH", str(test_dir / "runs.db"))
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setenv("AUTH_COOKIE_SECRET", "test-auth-secret-0123456789-strong")
    monkeypatch.setenv("ADMIN_TOKEN", "test-admin-token")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("ANALYTICS_HEARTBEAT_SECONDS", "30")
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "http://127.0.0.1:8000,http://127.0.0.1:5173,http://localhost:5173,https://frontend-amber-three-62.vercel.app",
    )
    _clear_caches()

    with TestClient(app) as client:
        yield client

    shutil.rmtree(test_dir, ignore_errors=True)
    _clear_caches()


def _origin_headers() -> dict[str, str]:
    return {
        "Origin": "http://127.0.0.1:8000",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _sign_in(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> AuthUser:
    def fake_verify_google_credential(self, credential: str) -> GoogleIdentity:
        assert credential == "valid-google-credential"
        return GoogleIdentity(
            google_sub="google-sub-123",
            email="pushkar@example.com",
            email_verified=True,
            display_name="Pushkar Tuse",
        )

    monkeypatch.setattr(
        "app.services.auth.AuthService.verify_google_credential",
        fake_verify_google_credential,
    )

    response = client.post(
        "/auth/google",
        headers=_origin_headers(),
        json={
            "credential": "valid-google-credential",
            "visitor_id": "visitor-1",
            "session_id": "session-1",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    return AuthUser(**payload["user"])


def _write_jobs_workbook(workbook_path: Path, rows: list[dict[str, object]]) -> Path:
    workbook_path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="jobs_final", index=False)
    return workbook_path


def test_google_sign_in_creates_user_and_restores_auth(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    assert user.email == "pushkar@example.com"
    assert user.display_name == "Pushkar Tuse"

    me_response = configured_client.get("/auth/me")

    assert me_response.status_code == 200
    assert me_response.json()["user"]["email"] == "pushkar@example.com"


def test_auth_config_hides_google_sign_in_when_secret_is_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_tmp_root = (Path("data") / "test-auth-analytics").resolve()
    workspace_tmp_root.mkdir(parents=True, exist_ok=True)
    test_dir = workspace_tmp_root / f"auth-analytics-{uuid4().hex}"
    test_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_PATH", str(test_dir / "runs.db"))
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setenv("AUTH_COOKIE_SECRET", "change-me")
    monkeypatch.setenv("ADMIN_TOKEN", "test-admin-token")
    monkeypatch.setenv("ANALYTICS_ENABLED", "true")
    monkeypatch.setenv("ANALYTICS_HEARTBEAT_SECONDS", "30")
    monkeypatch.setenv("FRONTEND_ORIGINS", "http://127.0.0.1:8000")
    _clear_caches()

    with TestClient(app) as client:
        response = client.get("/auth/config")
        readiness = client.get("/health/readiness")

    shutil.rmtree(test_dir, ignore_errors=True)
    _clear_caches()

    assert response.status_code == 200
    assert response.json()["google_client_id"] == ""
    assert readiness.status_code == 200
    assert readiness.json()["auth_configured"] is False
    assert readiness.json()["auth_cookie_secret_configured"] is False


def test_auth_cookie_uses_secure_none_and_root_path_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_tmp_root = (Path("data") / "test-auth-analytics").resolve()
    workspace_tmp_root.mkdir(parents=True, exist_ok=True)
    test_dir = workspace_tmp_root / f"auth-analytics-{uuid4().hex}"
    test_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_PATH", str(test_dir / "runs.db"))
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setenv("AUTH_COOKIE_SECRET", "test-auth-secret-0123456789-strong")
    monkeypatch.setenv("ADMIN_TOKEN", "test-admin-token")
    monkeypatch.setenv("FRONTEND_ORIGINS", "https://frontend-amber-three-62.vercel.app")
    _clear_caches()

    def fake_verify_google_credential(self, credential: str) -> GoogleIdentity:
        assert credential == "valid-google-credential"
        return GoogleIdentity(
            google_sub="google-sub-123",
            email="pushkar@example.com",
            email_verified=True,
            display_name="Pushkar Tuse",
        )

    monkeypatch.setattr(
        "app.services.auth.AuthService.verify_google_credential",
        fake_verify_google_credential,
    )

    with TestClient(app) as client:
        response = client.post(
            "/auth/google",
            headers={
                "Origin": "https://frontend-amber-three-62.vercel.app",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "credential": "valid-google-credential",
                "visitor_id": "visitor-1",
                "session_id": "session-1",
            },
        )

    shutil.rmtree(test_dir, ignore_errors=True)
    _clear_caches()

    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "secure" in set_cookie
    assert "path=/" in set_cookie
    assert "samesite=none" in set_cookie


def test_runs_require_google_sign_in(configured_client: TestClient) -> None:
    response = configured_client.post(
        "/runs",
        headers=_origin_headers(),
        json={
            "roles": ["Direct Tax"],
            "visitor_id": "visitor-1",
            "session_id": "session-1",
        },
    )

    assert response.status_code == 401


def test_detailed_pdf_download_requires_google_sign_in(configured_client: TestClient) -> None:
    response = configured_client.get("/runs/run-123/download/pdf-detailed")

    assert response.status_code == 401


def test_signed_in_run_flow_records_start_and_download_events(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    from app.deps import get_analytics_repository, get_run_repository

    run_repository = get_run_repository()
    analytics_repository = get_analytics_repository()
    export_path = (Path("data") / "test-auth-analytics" / "Life^2-test-run.xlsx").resolve()
    export_path.write_bytes(b"workbook")

    class StubOrchestrator:
        def create_run(self, request: RunCreateRequest, *, user_id: str | None) -> RunRecord:
            run = RunRecord(
                run_id="run-123",
                status="queued",
                phase="queued",
                progress_percent=0,
                current_role=None,
                jobs_found=0,
                urls_visited=0,
                export_path=None,
                error_message=None,
                started_at=utc_now_iso(),
                completed_at=None,
            )
            return run_repository.create_run(run, request, user_id=user_id)

        def execute_run(self, run_id: str, request: RunCreateRequest) -> None:
            run_repository.update_run(
                run_id,
                status="completed",
                export_path=str(export_path),
                completed_at=utc_now_iso(),
            )
            run_repository.update_run_progress(
                run_id,
                status="completed",
                phase="completed",
                progress_percent=100,
                current_role=request.roles[0],
                jobs_found=3,
                urls_visited=7,
            )
            analytics_repository.record_event(
                visitor_id=request.visitor_id or "visitor-1",
                session_id=request.session_id or "session-1",
                user_id=user.user_id,
                event_type="curation_completed",
                page="/",
                domain=request.domain,
                role=request.roles[0],
                run_id=run_id,
                metadata={"listing_time_limit_hours": request.listing_time_limit_hours},
            )

        def get_run(self, run_id: str) -> RunRecord | None:
            return run_repository.get_run(run_id)

    monkeypatch.setattr("app.api.routes.runs.get_orchestrator", lambda: StubOrchestrator())

    create_response = configured_client.post(
        "/runs",
        headers=_origin_headers(),
        json={
            "domain": "Software Engineering",
            "roles": ["Backend Engineer"],
            "locations": ["Mumbai"],
            "listing_time_limit_hours": 72,
            "visitor_id": "visitor-1",
            "session_id": "session-1",
        },
    )

    assert create_response.status_code == 202
    assert create_response.json()["run_id"] == "run-123"

    status_response = configured_client.get("/runs/run-123")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "completed"

    download_response = configured_client.get("/runs/run-123/download")
    assert download_response.status_code == 200
    assert "Life%5E2-test-run.xlsx" in download_response.headers["content-disposition"]

    summary_response = configured_client.get(
        "/admin/analytics/summary",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert summary["signed_in_users"] == 1
    assert summary["curation_started"] == 1
    assert summary["completed_runs"] == 1
    assert summary["excel_downloads"] == 1
    assert summary["domain_split"][0]["domain"] == "Software Engineering"

    visitors_response = configured_client.get(
        "/admin/analytics/visitors",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert visitors_response.status_code == 200
    visitors = visitors_response.json()["rows"]
    assert visitors[0]["email"] == "pushkar@example.com"
    assert visitors[0]["runs_triggered"] == 1
    assert visitors[0]["downloads"] == 1

    events_response = configured_client.get(
        "/admin/analytics/events",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert events_response.status_code == 200
    domain_events = [
        row for row in events_response.json()["rows"] if row["event_type"] == "curation_started"
    ]
    assert domain_events[0]["domain"] == "Software Engineering"
    assert domain_events[0]["metadata"]["listing_time_limit_hours"] == 72


def test_authenticated_pdf_download_returns_application_pdf(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    from app.deps import get_run_repository

    run_repository = get_run_repository()
    export_path = _write_jobs_workbook(
        (Path("data") / "test-auth-analytics" / f"Life^2-pdf-{uuid4().hex}.xlsx").resolve(),
        [
            {
                "Relevance Score": 95,
                "Job Title": "Direct Tax Analyst",
                "Company Name": "Example Advisory",
                "Location": "Mumbai",
                "Salary / Expected Pay": "10 LPA",
                "Date Posted": "2 hours ago",
                "Apply Link": "https://example.com/jobs/tax-1",
            }
        ],
    )

    request = RunCreateRequest(
        domain="Finance",
        roles=["Direct Tax"],
        visitor_id="visitor-1",
        session_id="session-1",
    )
    run = RunRecord(
        run_id="run-pdf",
        status="completed",
        phase="completed",
        progress_percent=100,
        current_role="Direct Tax",
        jobs_found=1,
        urls_visited=3,
        export_path=str(export_path),
        error_message=None,
        started_at=utc_now_iso(),
        completed_at=utc_now_iso(),
    )
    run_repository.create_run(run, request, user_id=user.user_id)

    class StubOrchestrator:
        def get_run(self, run_id: str) -> RunRecord | None:
            return run_repository.get_run(run_id)

    monkeypatch.setattr("app.api.routes.runs.get_orchestrator", lambda: StubOrchestrator())

    response = configured_client.get("/runs/run-pdf/download/pdf")

    export_path.unlink(missing_ok=True)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert ".pdf" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF")


def test_authenticated_detailed_pdf_download_returns_application_pdf(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    from app.deps import get_run_repository

    run_repository = get_run_repository()
    export_path = _write_jobs_workbook(
        (Path("data") / "test-auth-analytics" / f"Life^2-pdf-detailed-{uuid4().hex}.xlsx").resolve(),
        [
            {
                "Domain": "Finance",
                "Role Seed": "CA Finance All",
                "Relevance Score": 95,
                "Job Title": "Direct Tax Analyst",
                "Company Name": "Example Advisory",
                "Job Type": "Full-time",
                "Employment Mode": "Hybrid",
                "Location": "Mumbai",
                "Experience": "0-2 years",
                "Salary Raw": "8-10 LPA",
                "Salary / Expected Pay": "9 LPA",
                "Salary Min": 800000,
                "Salary Max": 1000000,
                "Currency": "INR",
                "Date Posted": "2 hours ago",
                "Skills Matched": "direct tax, gst",
                "Job Description": "Freshers welcome for direct tax and reporting work.",
                "Apply Link": "https://example.com/jobs/tax-1",
                "Source": "linkedin_public",
                "Scraped At": utc_now_iso(),
            }
        ],
    )

    request = RunCreateRequest(
        domain="Finance",
        roles=["CA Finance All"],
        visitor_id="visitor-1",
        session_id="session-1",
    )
    run = RunRecord(
        run_id="run-pdf-detailed",
        status="completed",
        phase="completed",
        progress_percent=100,
        current_role="CA Finance All",
        jobs_found=1,
        urls_visited=3,
        export_path=str(export_path),
        error_message=None,
        started_at=utc_now_iso(),
        completed_at=utc_now_iso(),
    )
    run_repository.create_run(run, request, user_id=user.user_id)

    class StubOrchestrator:
        def get_run(self, run_id: str) -> RunRecord | None:
            return run_repository.get_run(run_id)

    monkeypatch.setattr("app.api.routes.runs.get_orchestrator", lambda: StubOrchestrator())

    response = configured_client.get("/runs/run-pdf-detailed/download/pdf-detailed")

    export_path.unlink(missing_ok=True)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert ".pdf" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF")


def test_pdf_download_returns_404_when_export_workbook_is_missing(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    from app.deps import get_run_repository

    run_repository = get_run_repository()
    missing_export_path = (Path("data") / "test-auth-analytics" / f"missing-{uuid4().hex}.xlsx").resolve()
    request = RunCreateRequest(
        domain="Finance",
        roles=["Direct Tax"],
        visitor_id="visitor-1",
        session_id="session-1",
    )
    run = RunRecord(
        run_id="run-missing-pdf",
        status="completed",
        phase="completed",
        progress_percent=100,
        current_role="Direct Tax",
        jobs_found=0,
        urls_visited=0,
        export_path=str(missing_export_path),
        error_message=None,
        started_at=utc_now_iso(),
        completed_at=utc_now_iso(),
    )
    run_repository.create_run(run, request, user_id=user.user_id)

    class StubOrchestrator:
        def get_run(self, run_id: str) -> RunRecord | None:
            return run_repository.get_run(run_id)

    monkeypatch.setattr("app.api.routes.runs.get_orchestrator", lambda: StubOrchestrator())

    response = configured_client.get("/runs/run-missing-pdf/download/pdf")

    assert response.status_code == 404
    assert response.json()["detail"] == "Export workbook not found for this run."


def test_pdf_download_rejects_unsupported_sheet(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _sign_in(configured_client, monkeypatch)

    from app.deps import get_run_repository

    run_repository = get_run_repository()
    export_path = _write_jobs_workbook(
        (Path("data") / "test-auth-analytics" / f"Life^2-pdf-{uuid4().hex}.xlsx").resolve(),
        [
            {
                "Relevance Score": 91,
                "Job Title": "Direct Tax Analyst",
                "Company Name": "Example Advisory",
                "Location": "Mumbai",
                "Salary / Expected Pay": "10 LPA",
                "Date Posted": "2 hours ago",
                "Apply Link": "https://example.com/jobs/tax-2",
            }
        ],
    )

    request = RunCreateRequest(
        domain="Finance",
        roles=["Direct Tax"],
        visitor_id="visitor-1",
        session_id="session-1",
    )
    run = RunRecord(
        run_id="run-unsupported-sheet",
        status="completed",
        phase="completed",
        progress_percent=100,
        current_role="Direct Tax",
        jobs_found=1,
        urls_visited=1,
        export_path=str(export_path),
        error_message=None,
        started_at=utc_now_iso(),
        completed_at=utc_now_iso(),
    )
    run_repository.create_run(run, request, user_id=user.user_id)

    class StubOrchestrator:
        def get_run(self, run_id: str) -> RunRecord | None:
            return run_repository.get_run(run_id)

    monkeypatch.setattr("app.api.routes.runs.get_orchestrator", lambda: StubOrchestrator())

    response = configured_client.get("/runs/run-unsupported-sheet/download/pdf?sheet=jobs_raw")

    export_path.unlink(missing_ok=True)

    assert response.status_code == 400
    assert response.json()["detail"] == "Only jobs_final PDF export is supported in Phase 1."


def test_analytics_events_accept_anonymous_sessions(configured_client: TestClient) -> None:
    response = configured_client.post(
        "/analytics/events",
        headers=_origin_headers(),
        json={
            "visitor_id": "anon-visitor",
            "session_id": "anon-session",
            "event_type": "session_start",
            "page": "/",
            "domain": "Finance",
            "metadata": {"source": "test"},
        },
    )

    assert response.status_code == 202

    summary_response = configured_client.get(
        "/admin/analytics/summary",
        headers={"Authorization": "Bearer test-admin-token"},
    )

    assert summary_response.status_code == 200
    assert summary_response.json()["total_visitors"] == 1


def test_same_google_user_can_link_multiple_visitors(
    configured_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_user = _sign_in(configured_client, monkeypatch)

    logout_response = configured_client.post("/auth/logout", headers={"Origin": "http://127.0.0.1:8000"})
    assert logout_response.status_code == 200

    second_user = _sign_in(configured_client, monkeypatch)
    assert second_user.user_id == first_user.user_id

    relink_response = configured_client.post(
        "/auth/google",
        headers=_origin_headers(),
        json={
            "credential": "valid-google-credential",
            "visitor_id": "visitor-2",
            "session_id": "session-2",
        },
    )
    assert relink_response.status_code == 200

    visitors_response = configured_client.get(
        "/admin/analytics/visitors",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert visitors_response.status_code == 200
    rows = visitors_response.json()["rows"]
    emails = [row["email"] for row in rows]
    assert emails.count("pushkar@example.com") == 2

    summary_response = configured_client.get(
        "/admin/analytics/summary",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert summary_response.status_code == 200
    assert summary_response.json()["signed_in_users"] == 1
    assert summary_response.json()["total_visitors"] == 2


def test_admin_endpoints_reject_missing_token(configured_client: TestClient) -> None:
    response = configured_client.get("/admin/analytics/summary")

    assert response.status_code == 401
