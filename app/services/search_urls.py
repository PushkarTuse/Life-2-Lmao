from __future__ import annotations

from urllib.parse import urlencode

LINKEDIN_SEARCH_BASE = "https://www.linkedin.com/jobs/search/"
LINKEDIN_GUEST_LISTING_BASE = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/"
LINKEDIN_GUEST_DETAIL_BASE = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"


def build_linkedin_search_url(
    *,
    keywords: str,
    location: str,
    freshness_seconds: int,
    start: int = 0,
) -> str:
    # The frontend selects an hour window; the backend normalizes that into the
    # LinkedIn guest-search freshness filter expressed as raw seconds.
    params = {
        "keywords": keywords,
        "location": location,
        "f_TPR": f"r{freshness_seconds}",
        "sortBy": "DD",
        "start": str(start),
    }
    return f"{LINKEDIN_SEARCH_BASE}?{urlencode(params)}"


def build_linkedin_guest_listing_url(
    *,
    keywords: str,
    location: str,
    freshness_seconds: int,
    start: int = 0,
) -> str:
    params = {
        "keywords": keywords,
        "location": location,
        "f_TPR": f"r{freshness_seconds}",
        "sortBy": "DD",
        "start": str(start),
    }
    return f"{LINKEDIN_GUEST_LISTING_BASE}?{urlencode(params)}"


def build_linkedin_guest_detail_url(job_id: str) -> str:
    return f"{LINKEDIN_GUEST_DETAIL_BASE}{job_id}"
