"""Rule-based relevance scorer with fresher focus, recency, prestige, salary, and domain signals."""
from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from app.config import BASE_DIR
from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.services.taxonomy import get_role_queries, get_role_tags

logger = logging.getLogger(__name__)

PRESTIGIOUS_COMPANIES_CSV = BASE_DIR / "configs" / "prestigious_companies.csv"
PRESTIGIOUS_COMPANIES_TXT = BASE_DIR / "configs" / "prestigious_companies.txt"
PRESTIGE_PRIORITY_BOOSTS = {
    1: 15,
    2: 10,
    3: 6,
}
SENIOR_TITLE_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"\bvice president\b|\bvp\b"), 45),
    (re.compile(r"\bdirector\b"), 45),
    (re.compile(r"\bchief\b"), 45),
    (re.compile(r"\bpartner\b"), 45),
    (re.compile(r"\bprincipal\b"), 40),
    (re.compile(r"\bsenior manager\b"), 40),
    (re.compile(r"\bmanager\b"), 35),
    (re.compile(r"\blead\b"), 35),
    (re.compile(r"\bhead\b"), 35),
    (re.compile(r"\bsr\.?\b"), 30),
    (re.compile(r"\bsenior\b"), 30),
)
FRESHER_TITLE_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"\banalyst\b"), 25),
    (re.compile(r"\bassociate\b"), 25),
    (re.compile(r"\bjunior\b"), 25),
    (re.compile(r"\bfresher[s]?\b"), 25),
    (re.compile(r"\btrainee\b"), 25),
    (re.compile(r"\bintern\b"), 20),
    (re.compile(r"\bentry[- ]level\b"), 25),
    (re.compile(r"\bgraduate\b"), 20),
    (re.compile(r"\bapprentice\b"), 20),
    (re.compile(r"\bl1\b"), 18),
    (re.compile(r"\bsde i\b"), 25),
    (re.compile(r"\bsde 1\b"), 25),
    (re.compile(r"\bassistant\b"), 20),
)
EXPERIENCE_RANGE_PATTERN = re.compile(r"(?<!\d)(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*(?:years?|yrs?)")
EXPERIENCE_PLUS_PATTERN = re.compile(r"(?<!\d)(\d{1,2})\s*\+\s*(?:years?|yrs?)")
EXPERIENCE_SINGLE_PATTERN = re.compile(r"(?<!\d)(\d{1,2})\s*(?:years?|yrs?)")
POSITIVE_DESCRIPTION_SIGNALS: tuple[tuple[str, int], ...] = (
    ("0-2 years", 12),
    ("0 to 2 years", 12),
    ("freshers", 12),
    ("fresher", 12),
    ("entry level", 12),
    ("campus hiring", 12),
    ("graduate trainee", 12),
    ("trainee", 8),
)
NEGATIVE_DESCRIPTION_SIGNALS: tuple[tuple[str, int], ...] = (
    ("10+ years", 35),
    ("8+ years", 30),
    ("5+ years", 24),
    ("managerial experience", 18),
    ("team lead", 18),
    ("leadership role", 18),
)


@dataclass(frozen=True, slots=True)
class PrestigeRule:
    company: str
    domain: str | None
    priority: int


@lru_cache(maxsize=4)
def _load_prestigious_company_rules(file_path: str | None = None) -> tuple[PrestigeRule, ...]:
    path = Path(file_path) if file_path else PRESTIGIOUS_COMPANIES_CSV
    if path.suffix.lower() == ".txt":
        return _load_txt_prestigious_companies(path)
    if path.exists():
        rules = _load_csv_prestigious_companies(path)
        if rules:
            return rules
    if file_path:
        return tuple()
    return _load_txt_prestigious_companies(PRESTIGIOUS_COMPANIES_TXT)


@lru_cache(maxsize=4)
def _load_csv_prestigious_companies(path: Path) -> tuple[PrestigeRule, ...]:
    rules: list[PrestigeRule] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw_row in reader:
            company = (raw_row.get("company") or "").strip()
            domain = (raw_row.get("domain") or "").strip() or None
            priority_text = (raw_row.get("priority") or "3").strip()
            if not company:
                continue
            try:
                priority = int(priority_text)
            except ValueError:
                priority = 3
            rules.append(
                PrestigeRule(
                    company=company.casefold(),
                    domain=domain,
                    priority=priority,
                )
            )
    return tuple(rules)


@lru_cache(maxsize=4)
def _load_txt_prestigious_companies(path: Path) -> tuple[PrestigeRule, ...]:
    if not path.exists():
        logger.warning("Prestigious companies file not found: %s", path)
        return tuple()

    rules: list[PrestigeRule] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            rules.append(PrestigeRule(company=stripped.casefold(), domain=None, priority=1))
    return tuple(rules)


def is_prestigious_company(
    company_name: str,
    *,
    domain: str | None = None,
    file_path: str | None = None,
) -> bool:
    if not company_name:
        return False
    company_lower = company_name.casefold()
    for rule in _load_prestigious_company_rules(file_path):
        if rule.domain and domain and rule.domain != domain:
            continue
        if rule.company in company_lower:
            return True
    if file_path is None and (domain is None or domain == "Finance"):
        for rule in _load_txt_prestigious_companies(PRESTIGIOUS_COMPANIES_TXT):
            if rule.company in company_lower:
                return True
    return False


def score_job(*, job: CanonicalJob, request: RunCreateRequest) -> int:
    score = 0
    title = (job.job_title or "").casefold()
    description = (job.job_description or "").casefold()
    location = (job.location or "").casefold()
    experience = (job.experience_text or "").casefold()

    for role in request.roles:
        score += _role_match_boost(
            domain=request.domain,
            role=role,
            title=title,
            description=description,
        )
        score += _domain_tag_boost(
            domain=request.domain,
            role=role,
            title=title,
            description=description,
        )

    score += _fresher_alignment_adjustment(
        title=title,
        description=description,
        experience=experience,
    )

    for keyword in request.keywords_include:
        keyword_lower = keyword.casefold()
        if keyword_lower in description or keyword_lower in title:
            score += 10

    for keyword in request.keywords_exclude:
        keyword_lower = keyword.casefold()
        if keyword_lower in description or keyword_lower in title:
            score -= 20

    if any(target.casefold() in location for target in request.locations):
        score += 15

    if any(target.casefold() in experience for target in request.experience):
        score += 15

    score += _salary_boost(job)
    score += _prestige_boost(job.company_name, request.domain)

    if _is_recent(job.date_posted, request.days_back):
        score += 10
    if _is_within_seconds(job.date_posted, request.priority_freshness_seconds):
        score += 15

    return max(0, min(score, 100))


def _prestige_boost(company_name: str, domain: str) -> int:
    if not company_name:
        return 0
    company_lower = company_name.casefold()
    best = 0
    for rule in _load_prestigious_company_rules():
        if rule.domain and rule.domain != domain:
            continue
        if rule.company in company_lower:
            best = max(best, PRESTIGE_PRIORITY_BOOSTS.get(rule.priority, 0))
    if best == 0 and domain == "Finance":
        for rule in _load_txt_prestigious_companies(PRESTIGIOUS_COMPANIES_TXT):
            if rule.company in company_lower:
                best = max(best, PRESTIGE_PRIORITY_BOOSTS[1])
    return best


def _domain_tag_boost(*, domain: str, role: str, title: str, description: str) -> int:
    boost = 0
    for tag in get_role_tags(domain, role):
        if tag and tag in title:
            boost += 6
        elif tag and tag in description:
            boost += 3
    return min(boost, 12)


def _fresher_alignment_adjustment(*, title: str, description: str, experience: str) -> int:
    return (
        _fresher_title_boost(title)
        - _senior_title_penalty(title)
        + _experience_signal_adjustment(experience)
        + _description_signal_adjustment(description)
    )


def _senior_title_penalty(title: str) -> int:
    penalty = 0
    for pattern, value in SENIOR_TITLE_PATTERNS:
        if pattern.search(title):
            penalty = max(penalty, value)
    return penalty


def _fresher_title_boost(title: str) -> int:
    boost = 0
    for pattern, value in FRESHER_TITLE_PATTERNS:
        if pattern.search(title):
            boost = max(boost, value)
    return boost


def _experience_signal_adjustment(experience_text: str) -> int:
    lower_years, upper_years = _extract_experience_bounds(experience_text)
    if lower_years is None and upper_years is None:
        return 0
    if (lower_years is not None and lower_years >= 10) or (upper_years is not None and upper_years >= 10):
        return -40
    if (lower_years is not None and lower_years >= 8) or (upper_years is not None and upper_years >= 8):
        return -36
    if (lower_years is not None and lower_years >= 5) or (upper_years is not None and upper_years >= 5):
        return -28
    if (lower_years is not None and lower_years >= 3) or (upper_years is not None and upper_years >= 4):
        return -10
    if upper_years is not None and upper_years <= 2:
        return 20
    if lower_years is not None and lower_years <= 2:
        return 16
    return 0


def _extract_experience_bounds(experience_text: str) -> tuple[int | None, int | None]:
    if not experience_text:
        return None, None
    match = EXPERIENCE_RANGE_PATTERN.search(experience_text)
    if match:
        try:
            return int(match.group(1)), int(match.group(2))
        except ValueError:
            return None, None
    match = EXPERIENCE_PLUS_PATTERN.search(experience_text)
    if match:
        try:
            lower_years = int(match.group(1))
        except ValueError:
            return None, None
        return lower_years, lower_years
    match = EXPERIENCE_SINGLE_PATTERN.search(experience_text)
    if match:
        try:
            exact_years = int(match.group(1))
        except ValueError:
            return None, None
        return exact_years, exact_years
    return None, None


def _description_signal_adjustment(description: str) -> int:
    positive = 0
    negative = 0
    for phrase, value in POSITIVE_DESCRIPTION_SIGNALS:
        if phrase in description:
            positive = max(positive, value)
    for phrase, value in NEGATIVE_DESCRIPTION_SIGNALS:
        if phrase in description:
            negative = max(negative, value)
    return positive - negative


def _is_recent(date_text: str | None, days_back: int) -> bool:
    posted = _parse_datetime(date_text)
    if posted is None:
        return False
    age_days = (datetime.now(UTC) - posted).days
    return age_days <= days_back


def _is_within_seconds(date_text: str | None, seconds: int) -> bool:
    posted = _parse_datetime(date_text)
    if posted is None:
        return False
    age_seconds = int((datetime.now(UTC) - posted).total_seconds())
    return age_seconds <= seconds


def _parse_datetime(date_text: str | None) -> datetime | None:
    if not date_text:
        return None
    try:
        posted = datetime.fromisoformat(date_text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=UTC)
    return posted.astimezone(UTC)


def _salary_boost(job: CanonicalJob) -> int:
    if not job.salary_text:
        return 0
    if job.salary_max is None:
        return 5
    if job.salary_max < 600_000:
        return 10
    if job.salary_max < 1_500_000:
        return 15
    if job.salary_max < 3_000_000:
        return 20
    return 25


def _role_match_boost(*, domain: str, role: str, title: str, description: str) -> int:
    best = 0
    seen: set[str] = set()
    candidates = [
        role.strip().casefold(),
        *[query.expanded_query.casefold() for query in get_role_queries(domain, role)],
    ]

    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)

        exact_points = 35 if candidate == role.strip().casefold() else 30
        partial_points = 25 if candidate == role.strip().casefold() else 20
        description_points = 10 if candidate == role.strip().casefold() else 8

        if candidate == title:
            best = max(best, exact_points)
        elif candidate in title:
            best = max(best, partial_points)
        elif candidate in description:
            best = max(best, description_points)

    return best
