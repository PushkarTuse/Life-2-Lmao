from app.services.search_urls import (
    build_linkedin_guest_detail_url,
    build_linkedin_guest_listing_url,
    build_linkedin_search_url,
)
from app.models.runs import RunCreateRequest
from pydantic import ValidationError


def test_linkedin_search_url_uses_time_window_and_recent_sort() -> None:
    url = build_linkedin_search_url(
        keywords="Direct Tax",
        location="Mumbai",
        freshness_seconds=86400,
    )

    assert "f_TPR=r86400" in url
    assert "sortBy=DD" in url
    assert "keywords=Direct+Tax" in url


def test_linkedin_guest_listing_url_supports_two_hour_boost_window() -> None:
    url = build_linkedin_guest_listing_url(
        keywords="CA Fresher",
        location="Pune",
        freshness_seconds=7200,
        start=25,
    )

    assert "f_TPR=r7200" in url
    assert "start=25" in url


def test_linkedin_guest_detail_url_uses_job_id() -> None:
    assert (
        build_linkedin_guest_detail_url("4408709987")
        == "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/4408709987"
    )


def test_run_request_normalizes_supported_listing_time_windows() -> None:
    request = RunCreateRequest(roles=["Direct Tax"], listing_time_limit_hours=6)

    assert request.listing_time_limit_hours == 6
    assert request.freshness_seconds == 21600
    assert request.priority_freshness_seconds == 7200
    assert request.days_back == 1


def test_run_request_defaults_invalid_listing_time_window_to_24_hours() -> None:
    request = RunCreateRequest(roles=["Direct Tax"], listing_time_limit_hours=12)

    assert request.listing_time_limit_hours == 24
    assert request.freshness_seconds == 86400


def test_run_request_derives_time_window_from_legacy_freshness_seconds() -> None:
    request = RunCreateRequest(roles=["Direct Tax"], freshness_seconds=259200)

    assert request.listing_time_limit_hours == 72
    assert request.freshness_seconds == 259200
    assert request.days_back == 3


def test_run_request_defaults_old_payload_without_domain_to_finance() -> None:
    request = RunCreateRequest(roles=["Direct Tax"])

    assert request.domain == "Finance"


def test_run_request_rejects_unknown_domain() -> None:
    try:
        RunCreateRequest(domain="Unknown Domain", roles=["Direct Tax"])
    except ValidationError as exc:
        assert "Unsupported domain" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("Expected invalid domain to raise ValidationError")
