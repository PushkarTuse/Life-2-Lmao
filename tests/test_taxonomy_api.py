from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_taxonomy_options_endpoint_returns_expected_domains_and_time_limits() -> None:
    client = TestClient(app)

    response = client.get("/taxonomy/options")

    assert response.status_code == 200
    payload = response.json()
    assert payload["default_domain"] == "Software Engineering"
    assert payload["default_listing_time_limit_hours"] == 24
    assert payload["time_limit_options_hours"] == [1, 6, 24, 72]
    assert [domain["name"] for domain in payload["domains"]] == [
        "Finance",
        "Software Engineering",
        "Graphic Design",
        "Ad Planning",
    ]
    assert payload["domains"][0]["default_role"] == "CA Finance All"
    assert payload["domains"][1]["default_role"] == "Software Engineering All"
