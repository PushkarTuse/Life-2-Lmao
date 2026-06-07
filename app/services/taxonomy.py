from __future__ import annotations

import csv
import logging
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import BASE_DIR

logger = logging.getLogger(__name__)

ROLE_QUERY_FILE = BASE_DIR / "configs" / "job_role_queries.csv"
SUPPORTED_DOMAINS = (
    "Finance",
    "Software Engineering",
    "Graphic Design",
    "Ad Planning",
)
SUPPORTED_TIME_LIMIT_HOURS = (1, 6, 24, 72)
DEFAULT_REQUEST_DOMAIN = "Finance"
DEFAULT_UI_DOMAIN = "Software Engineering"
DEFAULT_LISTING_TIME_LIMIT_HOURS = 24
DEFAULT_ROLE_BY_DOMAIN = {
    "Finance": "CA Finance All",
    "Software Engineering": "Software Engineering All",
    "Graphic Design": "Graphic Design All",
    "Ad Planning": "Ad Planning All",
}
_DOMAIN_LOOKUP = {domain.casefold(): domain for domain in SUPPORTED_DOMAINS}


@dataclass(frozen=True, slots=True)
class TaxonomyRow:
    domain: str
    input_role: str
    expanded_query: str
    category: str
    priority: int
    tags: tuple[str, ...]


def get_supported_domains() -> tuple[str, ...]:
    return SUPPORTED_DOMAINS


def get_supported_time_limit_hours() -> tuple[int, ...]:
    return SUPPORTED_TIME_LIMIT_HOURS


def normalize_domain(domain: str | None) -> str:
    if domain is None or not str(domain).strip():
        return DEFAULT_REQUEST_DOMAIN
    normalized = _DOMAIN_LOOKUP.get(str(domain).strip().casefold())
    if normalized is None:
        raise ValueError(f"Unsupported domain: {domain}")
    return normalized


def normalize_listing_time_limit_hours(value: int | str | None) -> int:
    try:
        hours = int(value) if value is not None else DEFAULT_LISTING_TIME_LIMIT_HOURS
    except (TypeError, ValueError):
        return DEFAULT_LISTING_TIME_LIMIT_HOURS
    if hours not in SUPPORTED_TIME_LIMIT_HOURS:
        return DEFAULT_LISTING_TIME_LIMIT_HOURS
    return hours


def derive_freshness_seconds(hours: int) -> int:
    return normalize_listing_time_limit_hours(hours) * 3600


def derive_priority_freshness_seconds(hours: int) -> int:
    return min(7200, derive_freshness_seconds(hours))


def derive_days_back(hours: int) -> int:
    return max(1, math.ceil(normalize_listing_time_limit_hours(hours) / 24))


def get_default_role_for_domain(domain: str | None) -> str:
    normalized_domain = normalize_domain(domain)
    return DEFAULT_ROLE_BY_DOMAIN.get(normalized_domain, DEFAULT_ROLE_BY_DOMAIN[DEFAULT_REQUEST_DOMAIN])


def get_roles_for_domain(domain: str | None, *, file_path: str | None = None) -> list[str]:
    normalized_domain = normalize_domain(domain)
    roles: list[str] = []
    seen: set[str] = set()
    for row in list_taxonomy_rows(file_path=file_path):
        if row.domain != normalized_domain:
            continue
        role_key = _normalize_role(row.input_role)
        if role_key in seen:
            continue
        seen.add(role_key)
        roles.append(row.input_role)
    return roles


def get_role_queries(
    domain: str | None,
    role: str,
    *,
    file_path: str | None = None,
) -> list[TaxonomyRow]:
    normalized_domain = normalize_domain(domain)
    taxonomy = load_role_query_taxonomy(file_path=file_path)
    normalized_role = _normalize_role(role)
    domain_taxonomy = taxonomy.get(normalized_domain, {})
    if normalized_role not in domain_taxonomy:
        cleaned_role = role.strip()
        return [
            TaxonomyRow(
                domain=normalized_domain,
                input_role=cleaned_role,
                expanded_query=cleaned_role,
                category="CUSTOM",
                priority=1,
                tags=(),
            )
        ]
    return list(domain_taxonomy[normalized_role])


def get_role_tags(
    domain: str | None,
    role: str,
    *,
    file_path: str | None = None,
) -> tuple[str, ...]:
    ordered_tags: list[str] = []
    seen: set[str] = set()
    for row in get_role_queries(domain, role, file_path=file_path):
        for tag in row.tags:
            if tag in seen:
                continue
            seen.add(tag)
            ordered_tags.append(tag)
    return tuple(ordered_tags)


def get_taxonomy_options(*, file_path: str | None = None) -> dict[str, object]:
    domains: list[dict[str, object]] = []
    for domain in get_supported_domains():
        roles = get_roles_for_domain(domain, file_path=file_path)
        if not roles:
            continue
        default_role = get_default_role_for_domain(domain)
        domains.append(
            {
                "name": domain,
                "default_role": default_role if default_role in roles else roles[0],
                "roles": roles,
            }
        )
    return {
        "default_domain": DEFAULT_UI_DOMAIN,
        "default_listing_time_limit_hours": DEFAULT_LISTING_TIME_LIMIT_HOURS,
        "time_limit_options_hours": list(get_supported_time_limit_hours()),
        "domains": domains,
    }


@lru_cache(maxsize=8)
def list_taxonomy_rows(*, file_path: str | None = None) -> tuple[TaxonomyRow, ...]:
    path = Path(file_path) if file_path else ROLE_QUERY_FILE
    rows = _read_role_query_file(path) if path.exists() else _default_role_queries()
    return tuple(rows)


@lru_cache(maxsize=8)
def load_role_query_taxonomy(*, file_path: str | None = None) -> dict[str, dict[str, tuple[TaxonomyRow, ...]]]:
    grouped: dict[str, dict[str, list[TaxonomyRow]]] = {
        domain: {} for domain in get_supported_domains()
    }
    seen_by_role: dict[tuple[str, str], set[str]] = {}

    for row in list_taxonomy_rows(file_path=file_path):
        role_key = _normalize_role(row.input_role)
        query_key = row.expanded_query.strip().casefold()
        if not role_key or not query_key:
            continue
        seen = seen_by_role.setdefault((row.domain, role_key), set())
        if query_key in seen:
            continue
        seen.add(query_key)
        grouped.setdefault(row.domain, {}).setdefault(role_key, []).append(row)

    return {
        domain: {
            role_key: tuple(sorted(definitions, key=lambda item: item.priority))
            for role_key, definitions in roles.items()
        }
        for domain, roles in grouped.items()
    }


def _read_role_query_file(path: Path) -> list[TaxonomyRow]:
    rows: list[TaxonomyRow] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = {name.strip().lower() for name in reader.fieldnames or []}
        legacy_mode = "domain" not in fieldnames

        for raw_row in reader:
            input_role = (raw_row.get("input_role") or "").strip()
            expanded_query = (raw_row.get("expanded_query") or "").strip()
            category = ((raw_row.get("category") or "CUSTOM").strip() or "CUSTOM")
            priority_text = (raw_row.get("priority") or "99").strip()
            if not input_role or not expanded_query:
                continue

            try:
                domain = DEFAULT_REQUEST_DOMAIN if legacy_mode else normalize_domain(raw_row.get("domain"))
            except ValueError:
                logger.warning(
                    "Skipping taxonomy row with unsupported domain in %s: %s",
                    path,
                    raw_row,
                )
                continue

            try:
                priority = int(priority_text)
            except ValueError:
                priority = 99

            rows.append(
                TaxonomyRow(
                    domain=domain,
                    input_role=input_role,
                    expanded_query=expanded_query,
                    category=category,
                    priority=priority,
                    tags=_parse_tags(raw_row.get("tags") or ""),
                )
            )
    return rows


def _default_role_queries() -> list[TaxonomyRow]:
    return [
        TaxonomyRow("Finance", "Direct Tax", "direct tax", "TAXATION", 1, ("tax", "corporate-tax", "ca")),
        TaxonomyRow(
            "Finance",
            "Direct Tax",
            "direct tax analyst",
            "TAXATION",
            1,
            ("tax", "direct-tax", "analyst"),
        ),
        TaxonomyRow(
            "Finance",
            "Direct Tax",
            "tax analyst fresher",
            "TAXATION",
            2,
            ("tax", "analyst", "fresher"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "audit associate",
            "AUDIT_AND_ASSURANCE",
            1,
            ("audit", "ca", "assurance"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "audit associate fresher",
            "AUDIT_AND_ASSURANCE",
            1,
            ("audit", "associate", "fresher"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "direct tax analyst",
            "TAXATION",
            1,
            ("tax", "ca", "direct-tax"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "finance analyst",
            "CORPORATE_FINANCE_AND_FPNA",
            1,
            ("finance", "analyst", "fp&a"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "finance analyst fresher",
            "CORPORATE_FINANCE_AND_FPNA",
            1,
            ("finance", "analyst", "fresher"),
        ),
        TaxonomyRow(
            "Finance",
            "CA Finance All",
            "entry level finance",
            "CORPORATE_FINANCE_AND_FPNA",
            2,
            ("finance", "entry-level", "fresher"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Software Engineering All",
            "associate software engineer",
            "GENERAL_SOFTWARE_ENTRY",
            1,
            ("software", "engineering", "entry-level"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Software Engineering All",
            "sde 1",
            "GENERAL_SOFTWARE_ENTRY",
            1,
            ("sde-1", "software", "entry-level"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Software Engineering All",
            "fresher software engineer",
            "GENERAL_SOFTWARE_ENTRY",
            1,
            ("software", "engineering", "fresher"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Backend Engineer",
            "backend engineer java",
            "BACKEND_ENGINEERING",
            1,
            ("backend", "java", "spring"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Backend Engineer",
            "backend developer fresher",
            "BACKEND_ENGINEERING",
            1,
            ("backend", "developer", "fresher"),
        ),
        TaxonomyRow(
            "Software Engineering",
            "Frontend Engineer",
            "frontend developer fresher",
            "FRONTEND_ENGINEERING",
            1,
            ("frontend", "developer", "fresher"),
        ),
        TaxonomyRow(
            "Graphic Design",
            "Graphic Design All",
            "junior graphic designer",
            "GENERAL_DESIGN",
            1,
            ("design", "graphic", "junior"),
        ),
        TaxonomyRow(
            "Graphic Design",
            "UI Designer",
            "junior ui designer",
            "UI_DESIGN",
            1,
            ("ui", "figma", "interface"),
        ),
        TaxonomyRow(
            "Ad Planning",
            "Ad Planning All",
            "media planner",
            "MEDIA_PLANNING",
            1,
            ("media", "planning", "campaign"),
        ),
        TaxonomyRow(
            "Ad Planning",
            "Performance Marketing",
            "performance marketing executive",
            "PERFORMANCE_MARKETING",
            1,
            ("performance", "paid-media", "campaign"),
        ),
    ]


def _parse_tags(value: str) -> tuple[str, ...]:
    tags: list[str] = []
    seen: set[str] = set()
    for raw_tag in value.split("|"):
        tag = raw_tag.strip().casefold()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
    return tuple(tags)


def _normalize_role(role: str) -> str:
    return role.strip().casefold()
