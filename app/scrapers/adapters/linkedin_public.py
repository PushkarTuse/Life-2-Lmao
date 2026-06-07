"""LinkedIn public guest scraper adapter."""
from __future__ import annotations

import logging
import math
import random
import re
import time
from datetime import UTC, datetime
from typing import Any, Callable, Sequence
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.scrapers.base import BaseScraper, ScrapeError, ScrapeProgress, ScrapeResult
from app.services.normalizer import normalize_job
from app.services.search_urls import build_linkedin_guest_detail_url, build_linkedin_guest_listing_url
from app.utils.dates import coerce_posted_date
from app.utils.text import normalize_multiline_text, normalize_whitespace
from app.utils.urls import canonicalize_url

logger = logging.getLogger(__name__)

LISTING_PAGE_SIZE = 25
REQUEST_TIMEOUT_SECONDS = 30
MAX_RETRIES = 2
RETRY_BACKOFF_BASE = 3.0
SALARY_LINE_MAX_LENGTH = 240
LINKEDIN_BASE_URL = "https://www.linkedin.com"
JOB_ID_PATTERN = re.compile(r"(\d{7,})")
SALARY_CONTEXT_PATTERN = re.compile(
    r"\b(?:salary|ctc|lpa|lakh|lakhs|crore|crores|stipend|compensation|pay|per annum|p\.?a\.?|per month|monthly)\b|/\s*(?:yr|year|yearly|mo|month)\b",
    re.IGNORECASE,
)
SALARY_EVIDENCE_PATTERN = re.compile(
    r"(?:₹\s*\d[\d,]*(?:\.\d+)?|rs\.?\s*\d[\d,]*(?:\.\d+)?|inr\s*\d[\d,]*(?:\.\d+)?|"
    r"\d[\d,]*(?:\.\d+)?\s*(?:lpa|lakhs?|cr|crores?|k|/yr|/year|/yearly|/mo|/month|per annum|p\.?a\.?|per month|monthly))",
    re.IGNORECASE,
)
VAGUE_SALARY_PATTERN = re.compile(
    r"(?:compensation structure|salary as per industry standards?|competitive compensation|"
    r"competitive salary|salary and perks|perks\s*&\s*benefits|benefits package)",
    re.IGNORECASE,
)
NON_JOB_SALARY_PATTERN = re.compile(
    r"(?:according to|talent report|report shows|students?|graduates?|candidates?|managed to|cross that mark|"
    r"lending book|branches\b|benchmark|expectation|reality|salary levels|%)",
    re.IGNORECASE,
)
YEARS_PATTERN = re.compile(r"(\d+\s*(?:-|–|to)\s*\d+|\d+)\s*\+?\s*years?", re.IGNORECASE)
class LinkedInPublicScraper(BaseScraper):
    name = "linkedin_public"

    def __init__(self) -> None:
        self.max_pages_per_query = 4
        self.max_queries_per_role = 8
        self.sleep_range_seconds = (0.35, 0.8)

    def search(
        self,
        *,
        role_seed: str,
        queries: Sequence[str],
        request: RunCreateRequest,
        progress_callback: Callable[[ScrapeProgress], None] | None = None,
    ) -> ScrapeResult:
        session = self._build_session()
        result = ScrapeResult()
        jobs: list[CanonicalJob] = []
        seen_job_ids: set[str] = set()
        selected_queries = self._select_queries(queries=queries, request=request)
        search_urls = self.build_search_urls(queries=selected_queries, request=request)
        total_search_urls = len(search_urls) or 1

        for search_index, search_url in enumerate(search_urls, start=1):
            if len(jobs) >= request.max_jobs_per_role:
                break

            self._emit_progress(
                progress_callback,
                phase="listing_fetch",
                jobs_found=len(jobs),
                urls_visited=result.urls_visited,
                current_query=search_url,
                query_index=search_index,
                total_queries=total_search_urls,
            )
            self._record_tested_url(result, search_url)
            try:
                listing_html = self._fetch_with_retry(session, search_url, result)
                result.urls_visited += 1
                self._emit_progress(
                    progress_callback,
                    phase="listing_fetch",
                    jobs_found=len(jobs),
                    urls_visited=result.urls_visited,
                    current_query=search_url,
                    query_index=search_index,
                    total_queries=total_search_urls,
                )
            except requests.RequestException as exc:
                result.errors.append(
                    ScrapeError(
                        source_name=self.name,
                        stage="listing_fetch",
                        error_type=type(exc).__name__,
                        message=str(exc),
                        url=search_url,
                    )
                )
                continue

            cards = self._parse_listing_cards(listing_html)
            if not cards:
                continue

            for detail_index, card in enumerate(cards, start=1):
                if len(jobs) >= request.max_jobs_per_role:
                    break
                if card["job_id"] in seen_job_ids:
                    continue
                if not self._company_allowed(card["company_name"], request):
                    continue
                if not self._is_within_window(card["date_posted"], request):
                    continue

                detail_url = build_linkedin_guest_detail_url(card["job_id"])
                try:
                    detail_html = self._fetch_with_retry(session, detail_url, result)
                    result.urls_visited += 1
                    if detail_index == 1 or detail_index % 5 == 0:
                        self._emit_progress(
                            progress_callback,
                            phase="detail_fetch",
                            jobs_found=len(jobs),
                            urls_visited=result.urls_visited,
                            current_query=search_url,
                            query_index=search_index,
                            total_queries=total_search_urls,
                        )
                except requests.RequestException as exc:
                    result.errors.append(
                        ScrapeError(
                            source_name=self.name,
                            stage="detail_fetch",
                            error_type=type(exc).__name__,
                            message=str(exc),
                            url=detail_url,
                        )
                    )
                    continue

                payload = self._parse_detail_payload(card=card, detail_html=detail_html)
                job = normalize_job(
                    run_id="pending",
                    role_seed=role_seed,
                    source_name=self.name,
                    source_url=payload["source_url"] or card["source_url"],
                    payload=payload,
                )
                job = job.model_copy(
                    update={
                        "apply_link": payload.get("apply_link") or job.source_url,
                        "matched_keywords": self._extract_matched_keywords(
                            role_seed=role_seed,
                            request=request,
                            job=job,
                            query_terms=selected_queries,
                        ),
                    }
                )
                if request.salary_required and not job.salary_text:
                    continue
                if not self._is_relevant_job(
                    role_seed=role_seed,
                    request=request,
                    job=job,
                    query_terms=selected_queries,
                ):
                    continue

                jobs.append(job)
                seen_job_ids.add(card["job_id"])
                if len(jobs) == 1 or len(jobs) % 5 == 0:
                    self._emit_progress(
                        progress_callback,
                        phase="detail_fetch",
                        jobs_found=len(jobs),
                        urls_visited=result.urls_visited,
                        current_query=search_url,
                        query_index=search_index,
                        total_queries=total_search_urls,
                    )
                self._sleep()

            self._emit_progress(
                progress_callback,
                phase="detail_fetch",
                jobs_found=len(jobs),
                urls_visited=result.urls_visited,
                current_query=search_url,
                query_index=search_index,
                total_queries=total_search_urls,
            )
            self._sleep()

        logger.info(
            "LinkedIn scraper collected %d jobs for role_seed=%s (%d URLs visited)",
            len(jobs),
            role_seed,
            result.urls_visited,
        )
        logger.info("LinkedIn status counts for role_seed=%s: %s", role_seed, result.status_counts)
        result.jobs = jobs
        return result

    def build_search_urls(self, *, queries: Sequence[str], request: RunCreateRequest) -> list[str]:
        urls: list[str] = []
        seen: set[str] = set()
        page_count = (
            self.max_pages_per_query
            if request.max_jobs_per_role >= 50
            else max(1, min(self.max_pages_per_query, math.ceil(request.max_jobs_per_role / LISTING_PAGE_SIZE)))
        )
        selected_queries = self._select_queries(queries=queries, request=request)
        for query in selected_queries:
            for location in request.locations or ["India"]:
                priority_url = build_linkedin_guest_listing_url(
                    keywords=query,
                    location=location,
                    freshness_seconds=request.priority_freshness_seconds,
                    start=0,
                )
                if priority_url not in seen:
                    seen.add(priority_url)
                    urls.append(priority_url)
                for page_number in range(page_count):
                    url = build_linkedin_guest_listing_url(
                        keywords=query,
                        location=location,
                        freshness_seconds=request.freshness_seconds,
                        start=page_number * LISTING_PAGE_SIZE,
                    )
                    if url not in seen:
                        seen.add(url)
                        urls.append(url)
        return urls

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.trust_env = False
        session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "en-US,en;q=0.9",
                "Cache-Control": "no-cache",
            }
        )
        return session

    def _fetch_with_retry(self, session: requests.Session, url: str, result: ScrapeResult) -> str:
        last_exc: requests.RequestException | None = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                logger.info("LinkedIn GET %s (attempt %d)", url, attempt + 1)
                response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
                self._record_status(result, str(response.status_code))
                logger.info("LinkedIn GET %s -> %d", url, response.status_code)

                if response.status_code == 429:
                    last_exc = requests.RequestException(f"429 Too Many Requests for {url}")
                    wait = RETRY_BACKOFF_BASE * (2**attempt) + random.uniform(0.5, 2.0)
                    logger.warning("Rate limited (429) on %s. Waiting %.1fs (attempt %d)", url, wait, attempt + 1)
                    time.sleep(wait)
                    continue

                if response.status_code >= 500 and attempt < MAX_RETRIES:
                    last_exc = requests.RequestException(f"{response.status_code} Server Error for {url}")
                    wait = RETRY_BACKOFF_BASE * (2**attempt)
                    logger.warning("Server error %d on %s. Retrying in %.1fs", response.status_code, url, wait)
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                return response.text
            except requests.Timeout as exc:
                last_exc = exc
                self._record_status(result, "timeout")
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_BASE * (2**attempt))
                    continue
                raise
            except requests.RequestException as exc:
                last_exc = exc
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code is not None and 400 <= status_code < 500 and status_code != 429:
                    raise
                self._record_status(result, self._exception_bucket(exc))
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_BASE * (2**attempt))
                    continue
                raise

        if last_exc is not None:
            raise last_exc
        raise requests.RequestException(f"Failed to fetch {url} after {MAX_RETRIES + 1} attempts")

    def _parse_listing_cards(self, listing_html: str) -> list[dict[str, str | None]]:
        soup = BeautifulSoup(listing_html, "lxml")
        cards: list[dict[str, str | None]] = []
        for node in soup.select(".base-search-card"):
            full_link = node.select_one("a.base-card__full-link")
            if full_link is None:
                continue

            href = full_link.get("href")
            job_id = self._extract_job_id(node.get("data-entity-urn") or href or "")
            if job_id is None:
                continue

            time_node = node.select_one("time")
            relative_text = self._clean_text(time_node)
            absolute_text = time_node.get("datetime") if time_node is not None else None
            cards.append(
                {
                    "job_id": job_id,
                    "source_url": self._canonical_job_url(href),
                    "job_title": self._clean_text(node.select_one(".base-search-card__title")),
                    "company_name": self._clean_text(node.select_one(".base-search-card__subtitle")),
                    "location": self._clean_text(node.select_one(".job-search-card__location")),
                    "date_posted": coerce_posted_date(
                        absolute_text=absolute_text,
                        relative_text=relative_text,
                    ),
                    "listed_at_text": relative_text,
                }
            )
        return cards

    def _parse_detail_payload(
        self,
        *,
        card: dict[str, str | None],
        detail_html: str,
    ) -> dict[str, str | None]:
        soup = BeautifulSoup(detail_html, "lxml")
        description_node = soup.select_one(".show-more-less-html__markup")
        description = normalize_multiline_text(
            description_node.get_text("\n", strip=True) if description_node is not None else ""
        )
        criteria = self._parse_job_criteria(soup)
        posted_text = self._clean_text(soup.select_one(".posted-time-ago__text")) or card["listed_at_text"]
        job_url = card["source_url"] or self._canonical_job_url(self._extract_title_link(soup))

        salary_text = self._extract_salary_from_criteria(soup) or self._extract_salary_text(description)

        return {
            "job_title": self._clean_text(soup.select_one(".top-card-layout__title")) or card["job_title"],
            "company_name": self._clean_text(soup.select_one(".topcard__org-name-link")) or card["company_name"],
            "location": self._extract_location_from_detail(soup) or card["location"],
            "date_posted": coerce_posted_date(relative_text=posted_text) or card["date_posted"],
            "job_type": criteria.get("employment type"),
            "employment_mode": self._extract_employment_mode(description=description),
            "experience_text": self._extract_experience_text(
                description=description,
                seniority_level=criteria.get("seniority level"),
            ),
            "salary_text": salary_text,
            "job_description": description,
            "apply_link": self._extract_apply_link(soup) or job_url,
            "source_url": job_url,
        }

    def _parse_job_criteria(self, soup: BeautifulSoup) -> dict[str, str]:
        criteria: dict[str, str] = {}
        for item in soup.select(".description__job-criteria-item"):
            key = self._clean_text(item.select_one(".description__job-criteria-subheader")).lower()
            value = self._clean_text(item.select_one(".description__job-criteria-text--criteria"))
            if key and value:
                criteria[key] = value
        return criteria

    def _extract_location_from_detail(self, soup: BeautifulSoup) -> str | None:
        for node in soup.select(".topcard__flavor-row .topcard__flavor"):
            value = self._clean_text(node)
            if value and "applicant" not in value.lower() and "ago" not in value.lower():
                if "," in value or "remote" in value.lower() or "hybrid" in value.lower():
                    return value
        return None

    def _extract_apply_link(self, soup: BeautifulSoup) -> str | None:
        link = soup.select_one("a.top-card-layout__cta--primary[href]")
        href = link.get("href") if link is not None else None
        if not href or "/login" in href:
            return None
        return canonicalize_url(urljoin(LINKEDIN_BASE_URL, href))

    def _extract_experience_text(self, *, description: str, seniority_level: str | None) -> str | None:
        match = YEARS_PATTERN.search(description)
        if match is not None:
            return f"{match.group(1)} years"

        lowered = description.lower()
        if "fresher" in lowered:
            return "Fresher"
        if "articleship" in lowered:
            return "Articleship"
        if seniority_level:
            return seniority_level
        return None

    def _extract_employment_mode(self, *, description: str) -> str | None:
        lowered = description.lower()
        if "hybrid" in lowered:
            return "Hybrid"
        if "remote" in lowered:
            return "Remote"
        if "on-site" in lowered or "onsite" in lowered:
            return "On-site"
        return None

    def _extract_salary_from_criteria(self, soup: BeautifulSoup) -> str | None:
        salary_node = soup.select_one(".salary-main-rail__salary-range")
        if salary_node is not None:
            salary_text = normalize_whitespace(salary_node.get_text(" ", strip=True))
            if self._is_valid_salary_line(salary_text):
                return salary_text

        compensation_node = soup.select_one(".compensation__salary")
        if compensation_node is not None:
            salary_text = normalize_whitespace(compensation_node.get_text(" ", strip=True))
            if self._is_valid_salary_line(salary_text):
                return salary_text
        return None

    def _extract_salary_text(self, description: str) -> str | None:
        for line in description.splitlines():
            normalized = normalize_whitespace(line)
            if self._is_valid_salary_line(normalized):
                return normalized
        return None

    def _extract_matched_keywords(
        self,
        *,
        role_seed: str,
        request: RunCreateRequest,
        job: CanonicalJob,
        query_terms: Sequence[str],
    ) -> list[str]:
        haystack = f"{job.job_title} {job.job_description or ''}".lower()
        candidates = [role_seed, *query_terms, *request.keywords_include]
        matches: list[str] = []
        for candidate in candidates:
            token = candidate.strip()
            if token and token.lower() in haystack and token not in matches:
                matches.append(token)
        return matches

    def _is_relevant_job(
        self,
        *,
        role_seed: str,
        request: RunCreateRequest,
        job: CanonicalJob,
        query_terms: Sequence[str],
    ) -> bool:
        haystack = f"{job.job_title} {job.job_description or ''}".lower()
        required_terms = [
            role_seed.lower(),
            *[query.lower() for query in query_terms],
            *[value.lower() for value in request.keywords_include],
        ]
        return any(term and term in haystack for term in required_terms)

    def _company_allowed(self, company_name: str | None, request: RunCreateRequest) -> bool:
        company = (company_name or "").lower()
        if request.company_include and not any(value.lower() in company for value in request.company_include):
            return False
        if request.company_exclude and any(value.lower() in company for value in request.company_exclude):
            return False
        return True

    def _is_within_window(self, posted_at: str | None, request: RunCreateRequest) -> bool:
        if not posted_at:
            return False
        try:
            posted_dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
        except ValueError:
            return False
        if posted_dt.tzinfo is None:
            posted_dt = posted_dt.replace(tzinfo=UTC)
        age_seconds = (datetime.now(UTC) - posted_dt.astimezone(UTC)).total_seconds()
        return age_seconds <= request.freshness_seconds

    def _select_queries(self, *, queries: Sequence[str], request: RunCreateRequest) -> list[str]:
        selected: list[str] = []
        seen: set[str] = set()
        for query in queries:
            normalized = self._normalize_query(query=query, request=request)
            if not normalized:
                continue
            key = normalized.lower()
            if key in seen:
                continue
            seen.add(key)
            selected.append(normalized)
            if len(selected) >= self.max_queries_per_role:
                break
        return selected

    def _normalize_query(self, *, query: str, request: RunCreateRequest) -> str:
        normalized = normalize_whitespace(query)
        for location in request.locations:
            suffix = f" {location.strip()}".lower()
            if normalized.lower().endswith(suffix):
                normalized = normalized[: -len(suffix)].strip()
                break
        return normalized

    def _extract_job_id(self, value: str) -> str | None:
        match = JOB_ID_PATTERN.search(value)
        if match is None:
            return None
        return match.group(1)

    def _extract_title_link(self, soup: BeautifulSoup) -> str | None:
        link = soup.select_one("a.topcard__link")
        return link.get("href") if link is not None else None

    def _canonical_job_url(self, href: str | None) -> str:
        if not href:
            return ""
        return canonicalize_url(urljoin(LINKEDIN_BASE_URL, href))

    def _clean_text(self, node: Any) -> str:
        if node is None:
            return ""
        text = node.get_text(" ", strip=True) if hasattr(node, "get_text") else str(node)
        return normalize_whitespace(text)

    def _sleep(self) -> None:
        time.sleep(random.uniform(*self.sleep_range_seconds))

    def _record_status(self, result: ScrapeResult, key: str) -> None:
        result.status_counts[key] = result.status_counts.get(key, 0) + 1

    def _record_tested_url(self, result: ScrapeResult, url: str) -> None:
        if url not in result.tested_urls:
            result.tested_urls.append(url)

    def _emit_progress(
        self,
        callback: Callable[[ScrapeProgress], None] | None,
        *,
        phase: str,
        jobs_found: int,
        urls_visited: int,
        current_query: str,
        query_index: int,
        total_queries: int,
    ) -> None:
        if callback is None:
            return
        callback(
            ScrapeProgress(
                phase=phase,
                jobs_found=jobs_found,
                urls_visited=urls_visited,
                current_query=current_query,
                query_index=query_index,
                total_queries=total_queries,
            )
        )

    def _exception_bucket(self, exc: requests.RequestException) -> str:
        name = type(exc).__name__.lower()
        if "proxy" in name:
            return "proxy_error"
        if "timeout" in name:
            return "timeout"
        if "connection" in name:
            return "connection_error"
        return "request_exception"

    def _is_valid_salary_line(self, value: str) -> bool:
        if not value or len(value) > SALARY_LINE_MAX_LENGTH:
            return False
        if VAGUE_SALARY_PATTERN.search(value) or NON_JOB_SALARY_PATTERN.search(value):
            return False
        return bool(
            any(char.isdigit() for char in value)
            and SALARY_CONTEXT_PATTERN.search(value)
            and SALARY_EVIDENCE_PATTERN.search(value)
        )
