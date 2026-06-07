from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def coerce_posted_date(
    *,
    absolute_text: str | None = None,
    relative_text: str | None = None,
    now: datetime | None = None,
) -> str | None:
    if relative_text:
        parsed_relative = parse_relative_posted_time(relative_text, now=now)
        if parsed_relative is not None:
            return parsed_relative

    if not absolute_text:
        return None

    normalized = absolute_text.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).replace(microsecond=0).isoformat()


def parse_relative_posted_time(value: str, *, now: datetime | None = None) -> str | None:
    cleaned = value.strip().lower()
    if not cleaned:
        return None

    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = cleaned.removeprefix("reposted ").strip()
    current_time = _ensure_utc(now)

    if cleaned in {"just now", "moments ago"}:
        return (current_time - timedelta(minutes=1)).replace(microsecond=0).isoformat()
    if cleaned == "yesterday":
        return (current_time - timedelta(days=1)).replace(microsecond=0).isoformat()
    if cleaned == "today":
        return current_time.replace(microsecond=0).isoformat()

    match = re.search(r"(\d+)\s+(minute|hour|day|week|month)s?\s+ago", cleaned)
    if match is None:
        return None

    amount = int(match.group(1))
    unit = match.group(2)
    delta = {
        "minute": timedelta(minutes=amount),
        "hour": timedelta(hours=amount),
        "day": timedelta(days=amount),
        "week": timedelta(weeks=amount),
        "month": timedelta(days=30 * amount),
    }[unit]
    return (current_time - delta).replace(microsecond=0).isoformat()


def _ensure_utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
