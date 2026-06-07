from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_frontend_root_serves_index() -> None:
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "Life<sup>2</sup> ?" in response.text
    assert "Start Curation" in response.text
    assert "Google sign-in" in response.text
    assert "listing-time-select" in response.text
    assert "Multi-Domain Job Discovery" in response.text
    assert "Download PDF" in response.text
    assert "Download Detailed PDF (Excel Replica)" in response.text
    assert "btn-download-pdf" in response.text
    assert "btn-download-pdf-detailed" in response.text
    assert '<option value="Software Engineering" selected>Software Engineering</option>' in response.text
    assert 'value="Software Engineering All" selected' in response.text


def test_frontend_assets_are_served() -> None:
    client = TestClient(app)

    css_response = client.get("/styles.css")
    js_response = client.get("/app.js")
    admin_js_response = client.get("/admin.js")
    config_response = client.get("/config.js")

    assert css_response.status_code == 200
    assert "--gold" in css_response.text
    assert js_response.status_code == 200
    assert "signInWithGoogle" in js_response.text
    assert "loadTaxonomyOptions" in js_response.text
    assert "populateRoleOptions" in js_response.text
    assert admin_js_response.status_code == 200
    assert "loadAnalytics" in admin_js_response.text
    assert "domainSplit" in admin_js_response.text
    assert config_response.status_code == 200
    assert "LIFE2_API_BASE" in config_response.text


def test_frontend_app_uses_credentialed_auth_fetches() -> None:
    client = TestClient(app)

    js_response = client.get("/app.js")

    assert js_response.status_code == 200
    script = js_response.text
    assert 'fetch(`${API_BASE}/auth/me`' in script
    assert 'fetch(`${API_BASE}/runs`' in script
    assert 'fetch(`${API_BASE}/runs/${encodeURIComponent(state.activeRunId)}/download`' in script
    assert 'download/pdf?sheet=jobs_final' in script
    assert 'download/pdf-detailed?sheet=jobs_final' in script
    assert 'window.open(downloadUrl, "_blank", "noopener")' in script
    assert 'credentials: "include"' in script
    assert "Session cookie was not available. Please sign in again." in script
    assert "authenticated request returned 401" in script
    assert "Preparing PDF..." in script
    assert "Preparing Detailed PDF..." in script


def test_vercel_frontend_uses_same_origin_api_proxy() -> None:
    config_script = Path("frontend/config.js").read_text(encoding="utf-8")
    vercel_config = json.loads(Path("frontend/vercel.json").read_text(encoding="utf-8"))

    assert "window.location.origin" in config_script
    assert "/api" in config_script
    assert vercel_config["headers"][0]["source"] == "/config.js"
    assert vercel_config["headers"][0]["headers"][0]["key"] == "Cache-Control"
    assert vercel_config["headers"][0]["headers"][0]["value"] == "no-store, max-age=0"
    assert vercel_config["rewrites"][0]["source"] == "/api/:path*"
    assert (
        vercel_config["rewrites"][0]["destination"]
        == "https://life2-job-discovery-tool-production.up.railway.app/:path*"
    )


def test_taxonomy_options_endpoint_is_served() -> None:
    client = TestClient(app)

    response = client.get("/taxonomy/options")

    assert response.status_code == 200
    assert response.json()["default_domain"] == "Software Engineering"


def test_admin_page_is_served() -> None:
    client = TestClient(app)

    response = client.get("/admin")

    assert response.status_code == 200
    assert "Admin Analytics" in response.text


def test_readiness_endpoint_is_served() -> None:
    client = TestClient(app)

    response = client.get("/health/readiness")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "auth_configured" in payload
    assert "analytics_enabled" in payload
