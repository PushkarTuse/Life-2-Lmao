from datetime import UTC, datetime

from app.utils.dates import coerce_posted_date, parse_relative_posted_time


def test_parse_relative_posted_time_supports_hours() -> None:
    now = datetime(2026, 4, 30, 12, 0, tzinfo=UTC)

    parsed = parse_relative_posted_time("2 hours ago", now=now)

    assert parsed == "2026-04-30T10:00:00+00:00"


def test_coerce_posted_date_prefers_relative_timestamp() -> None:
    now = datetime(2026, 4, 30, 12, 0, tzinfo=UTC)

    parsed = coerce_posted_date(
        absolute_text="2026-04-28",
        relative_text="39 minutes ago",
        now=now,
    )

    assert parsed == "2026-04-30T11:21:00+00:00"
