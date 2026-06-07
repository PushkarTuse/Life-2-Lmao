from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from app.db.sqlite import connect
from app.models.auth import AuthUser
from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest, RunRecord
from app.utils.dates import utc_now_iso


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _safe_json(value: str) -> dict[str, object]:
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return decoded if isinstance(decoded, dict) else {}


class RunRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def create_run(self, run: RunRecord, request: RunCreateRequest, *, user_id: str | None) -> RunRecord:
        with connect(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO runs (
                    run_id,
                    request_json,
                    user_id,
                    visitor_id,
                    session_id,
                    status,
                    phase,
                    progress_percent,
                    current_role,
                    jobs_found,
                    urls_visited,
                    export_path,
                    error_message,
                    started_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    request.model_dump_json(),
                    user_id,
                    request.visitor_id,
                    request.session_id,
                    run.status,
                    run.phase,
                    run.progress_percent,
                    run.current_role,
                    run.jobs_found,
                    run.urls_visited,
                    run.export_path,
                    run.error_message,
                    run.started_at,
                ),
            )
        return run

    def update_run(
        self,
        run_id: str,
        *,
        status: str,
        export_path: str | None = None,
        error_message: str | None = None,
        completed_at: str | None = None,
    ) -> None:
        with connect(self.database_path) as connection:
            connection.execute(
                """
                UPDATE runs
                SET status = ?, export_path = ?, error_message = ?, completed_at = ?
                WHERE run_id = ?
                """,
                (status, export_path, error_message, completed_at, run_id),
            )

    def update_run_progress(
        self,
        run_id: str,
        *,
        phase: str,
        progress_percent: int | None = None,
        current_role: str | None = None,
        jobs_found: int | None = None,
        urls_visited: int | None = None,
        status: str | None = None,
    ) -> None:
        with connect(self.database_path) as connection:
            connection.execute(
                """
                UPDATE runs
                SET
                    status = COALESCE(?, status),
                    phase = ?,
                    progress_percent = COALESCE(?, progress_percent),
                    current_role = COALESCE(?, current_role),
                    jobs_found = COALESCE(?, jobs_found),
                    urls_visited = COALESCE(?, urls_visited)
                WHERE run_id = ?
                """,
                (
                    status,
                    phase,
                    progress_percent,
                    current_role,
                    jobs_found,
                    urls_visited,
                    run_id,
                ),
            )

    def get_run(self, run_id: str) -> RunRecord | None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT
                    run_id,
                    status,
                    phase,
                    progress_percent,
                    current_role,
                    jobs_found,
                    urls_visited,
                    export_path,
                    error_message,
                    started_at,
                    completed_at
                FROM runs
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()

        if row is None:
            return None
        return RunRecord(**dict(row))

    def get_run_context(self, run_id: str) -> dict[str, object] | None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT run_id, user_id, visitor_id, session_id, request_json, status, export_path
                FROM runs
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        payload = dict(row)
        payload["request_json"] = _safe_json(str(payload["request_json"]))
        return payload

    def record_jobs(self, run_id: str, jobs: list[CanonicalJob]) -> None:
        rows = [
            (run_id, job.hash_id, json.dumps(job.model_dump(mode="json"), ensure_ascii=False))
            for job in jobs
        ]
        with connect(self.database_path) as connection:
            connection.executemany(
                """
                INSERT OR REPLACE INTO jobs (run_id, hash_id, payload_json)
                VALUES (?, ?, ?)
                """,
                rows,
            )

    def record_error(
        self,
        run_id: str,
        *,
        source_name: str,
        stage: str,
        error_type: str,
        message: str,
        url: str | None = None,
    ) -> None:
        with connect(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO run_errors (run_id, source_name, stage, url, error_type, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, source_name, stage, url, error_type, message, utc_now_iso()),
            )

    def count_errors(self, run_id: str) -> int:
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT COUNT(*)
                FROM run_errors
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def list_errors(self, run_id: str) -> list[dict[str, str | None]]:
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT source_name, stage, url, error_type, message, created_at
                FROM run_errors
                WHERE run_id = ?
                ORDER BY id ASC
                """,
                (run_id,),
            ).fetchall()
        return [dict(row) for row in rows]


class AnalyticsRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def upsert_user(
        self,
        *,
        google_sub: str,
        email: str,
        email_verified: bool,
        display_name: str | None,
    ) -> AuthUser:
        now = utc_now_iso()
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT user_id, first_seen_at
                FROM users
                WHERE google_sub = ?
                """,
                (google_sub,),
            ).fetchone()
            if row is None:
                user_id = str(uuid4())
                connection.execute(
                    """
                    INSERT INTO users (
                        user_id,
                        google_sub,
                        email,
                        email_verified,
                        display_name,
                        first_seen_at,
                        last_seen_at,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, google_sub, email, int(email_verified), display_name, now, now, now),
                )
            else:
                user_id = str(row["user_id"])
                connection.execute(
                    """
                    UPDATE users
                    SET email = ?, email_verified = ?, display_name = ?, last_seen_at = ?
                    WHERE user_id = ?
                    """,
                    (email, int(email_verified), display_name, now, user_id),
                )
        user = self.get_user_by_id(user_id)
        if user is None:  # pragma: no cover
            raise RuntimeError("User row missing immediately after upsert")
        return user

    def get_user_by_id(self, user_id: str) -> AuthUser | None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT user_id, email, display_name, email_verified, first_seen_at, last_seen_at
                FROM users
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        payload = dict(row)
        payload["email_verified"] = bool(payload["email_verified"])
        return AuthUser(**payload)

    def touch_user(self, user_id: str) -> None:
        with connect(self.database_path) as connection:
            connection.execute(
                """
                UPDATE users
                SET last_seen_at = ?
                WHERE user_id = ?
                """,
                (utc_now_iso(), user_id),
            )

    def upsert_visitor(
        self,
        visitor_id: str,
        *,
        user_id: str | None = None,
        country: str | None = None,
        region: str | None = None,
        city: str | None = None,
        increment_visit: bool = False,
    ) -> None:
        now = utc_now_iso()
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT linked_user_id, visit_count, approximate_country, approximate_region, approximate_city
                FROM visitors
                WHERE visitor_id = ?
                """,
                (visitor_id,),
            ).fetchone()
            if row is None:
                connection.execute(
                    """
                    INSERT INTO visitors (
                        visitor_id,
                        linked_user_id,
                        first_seen_at,
                        last_seen_at,
                        visit_count,
                        approximate_country,
                        approximate_region,
                        approximate_city,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (visitor_id, user_id, now, now, 1, country, region, city, now),
                )
                return

            visit_count = int(row["visit_count"]) + (1 if increment_visit else 0)
            connection.execute(
                """
                UPDATE visitors
                SET
                    linked_user_id = COALESCE(?, linked_user_id),
                    last_seen_at = ?,
                    visit_count = ?,
                    approximate_country = COALESCE(approximate_country, ?),
                    approximate_region = COALESCE(approximate_region, ?),
                    approximate_city = COALESCE(approximate_city, ?)
                WHERE visitor_id = ?
                """,
                (user_id, now, visit_count, country, region, city, visitor_id),
            )

    def start_or_touch_session(
        self,
        session_id: str,
        visitor_id: str,
        *,
        user_id: str | None = None,
        page: str | None = None,
        country: str | None = None,
        region: str | None = None,
        city: str | None = None,
        occurred_at: str | None = None,
    ) -> None:
        timestamp = occurred_at or utc_now_iso()
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT session_id
                FROM sessions
                WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                connection.execute(
                    """
                    INSERT INTO sessions (
                        session_id,
                        visitor_id,
                        user_id,
                        started_at,
                        last_seen_at,
                        ended_at,
                        duration_seconds,
                        entry_path,
                        exit_path,
                        approximate_country,
                        approximate_region,
                        approximate_city,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, NULL, NULL, ?, NULL, ?, ?, ?, ?)
                    """,
                    (session_id, visitor_id, user_id, timestamp, timestamp, page, country, region, city, timestamp),
                )
                return

            connection.execute(
                """
                UPDATE sessions
                SET
                    user_id = COALESCE(?, user_id),
                    last_seen_at = ?,
                    approximate_country = COALESCE(approximate_country, ?),
                    approximate_region = COALESCE(approximate_region, ?),
                    approximate_city = COALESCE(approximate_city, ?)
                WHERE session_id = ?
                """,
                (user_id, timestamp, country, region, city, session_id),
            )

    def end_session(self, session_id: str, *, exit_path: str | None = None, occurred_at: str | None = None) -> None:
        ended_at = occurred_at or utc_now_iso()
        with connect(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT started_at
                FROM sessions
                WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return
            duration_seconds = max(0, int((_parse_iso(ended_at) - _parse_iso(str(row["started_at"]))).total_seconds()))
            connection.execute(
                """
                UPDATE sessions
                SET
                    ended_at = ?,
                    exit_path = COALESCE(?, exit_path),
                    last_seen_at = ?,
                    duration_seconds = ?
                WHERE session_id = ?
                """,
                (ended_at, exit_path, ended_at, duration_seconds, session_id),
            )

    def link_identity(self, visitor_id: str | None, session_id: str | None, user_id: str) -> None:
        with connect(self.database_path) as connection:
            if visitor_id:
                connection.execute(
                    """
                    UPDATE visitors
                    SET linked_user_id = ?, last_seen_at = ?
                    WHERE visitor_id = ?
                    """,
                    (user_id, utc_now_iso(), visitor_id),
                )
            if session_id:
                connection.execute(
                    """
                    UPDATE sessions
                    SET user_id = ?, last_seen_at = ?
                    WHERE session_id = ?
                    """,
                    (user_id, utc_now_iso(), session_id),
                )

    def record_event(
        self,
        *,
        visitor_id: str,
        session_id: str,
        user_id: str | None,
        event_type: str,
        page: str | None = None,
        domain: str | None = None,
        role: str | None = None,
        run_id: str | None = None,
        metadata: dict[str, object] | None = None,
        occurred_at: str | None = None,
    ) -> None:
        if event_type == "session_heartbeat":
            self.start_or_touch_session(
                session_id,
                visitor_id,
                user_id=user_id,
                page=page,
                occurred_at=occurred_at,
            )
            if user_id:
                self.touch_user(user_id)
            return

        payload = json.dumps(metadata or {}, ensure_ascii=False)
        created_at = occurred_at or utc_now_iso()
        with connect(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO analytics_events (
                    visitor_id,
                    session_id,
                    user_id,
                    event_type,
                    page,
                    domain,
                    role,
                    run_id,
                    metadata_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (visitor_id, session_id, user_id, event_type, page, domain, role, run_id, payload, created_at),
            )
        if user_id:
            self.touch_user(user_id)

    def close_stale_sessions(self, *, timeout_seconds: int) -> None:
        cutoff = datetime.now(UTC) - timedelta(seconds=timeout_seconds)
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT session_id, started_at, last_seen_at
                FROM sessions
                WHERE ended_at IS NULL
                """
            ).fetchall()
            for row in rows:
                last_seen = _parse_iso(str(row["last_seen_at"]))
                if last_seen >= cutoff:
                    continue
                duration_seconds = max(
                    0,
                    int((last_seen - _parse_iso(str(row["started_at"]))).total_seconds()),
                )
                connection.execute(
                    """
                    UPDATE sessions
                    SET ended_at = ?, duration_seconds = ?
                    WHERE session_id = ?
                    """,
                    (str(row["last_seen_at"]), duration_seconds, row["session_id"]),
                )

    def get_admin_summary(self, *, timeout_seconds: int) -> dict[str, object]:
        self.close_stale_sessions(timeout_seconds=timeout_seconds)
        with connect(self.database_path) as connection:
            signed_in_users = int(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0])
            total_visitors = int(connection.execute("SELECT COUNT(*) FROM visitors").fetchone()[0])
            unique_anonymous_visitors = int(
                connection.execute("SELECT COUNT(*) FROM visitors WHERE linked_user_id IS NULL").fetchone()[0]
            )
            returning_visitors = int(
                connection.execute("SELECT COUNT(*) FROM visitors WHERE visit_count > 1").fetchone()[0]
            )
            total_sessions = int(connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])
            average_session_seconds = connection.execute(
                "SELECT AVG(duration_seconds) FROM sessions WHERE duration_seconds IS NOT NULL"
            ).fetchone()[0]
            event_counts = {
                key: int(
                    connection.execute(
                        "SELECT COUNT(*) FROM analytics_events WHERE event_type = ?",
                        (key,),
                    ).fetchone()[0]
                )
                for key in (
                    "page_view",
                    "curation_started",
                    "curation_completed",
                    "curation_degraded",
                    "curation_failed",
                    "excel_download_clicked",
                )
            }
            top_roles_selected = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT role, COUNT(*) AS count
                    FROM analytics_events
                    WHERE event_type = 'role_selected' AND role IS NOT NULL
                    GROUP BY role
                    ORDER BY count DESC, role ASC
                    LIMIT 10
                    """
                ).fetchall()
            ]
            top_roles_triggered = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT role, COUNT(*) AS count
                    FROM analytics_events
                    WHERE event_type = 'curation_started' AND role IS NOT NULL
                    GROUP BY role
                    ORDER BY count DESC, role ASC
                    LIMIT 10
                    """
                ).fetchall()
            ]
            country_split = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT approximate_country AS country, COUNT(*) AS count
                    FROM visitors
                    WHERE approximate_country IS NOT NULL
                    GROUP BY approximate_country
                    ORDER BY count DESC, approximate_country ASC
                    LIMIT 10
                    """
                ).fetchall()
            ]
            domain_split = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT domain, COUNT(*) AS count
                    FROM analytics_events
                    WHERE event_type = 'curation_started' AND domain IS NOT NULL
                    GROUP BY domain
                    ORDER BY count DESC, domain ASC
                    LIMIT 10
                    """
                ).fetchall()
            ]

        return {
            "signed_in_users": signed_in_users,
            "total_visitors": total_visitors,
            "unique_anonymous_visitors": unique_anonymous_visitors,
            "returning_visitors": returning_visitors,
            "new_visitors": max(0, total_visitors - returning_visitors),
            "total_sessions": total_sessions,
            "average_session_seconds": float(average_session_seconds or 0),
            "page_views": event_counts["page_view"],
            "curation_started": event_counts["curation_started"],
            "completed_runs": event_counts["curation_completed"],
            "degraded_runs": event_counts["curation_degraded"],
            "failed_runs": event_counts["curation_failed"],
            "excel_downloads": event_counts["excel_download_clicked"],
            "top_roles_selected": top_roles_selected,
            "top_roles_triggered": top_roles_triggered,
            "country_split": country_split,
            "domain_split": domain_split,
        }

    def list_admin_visitors(self, *, timeout_seconds: int, limit: int = 200) -> list[dict[str, object]]:
        self.close_stale_sessions(timeout_seconds=timeout_seconds)
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT
                    v.visitor_id,
                    v.linked_user_id AS user_id,
                    u.email,
                    u.display_name,
                    v.first_seen_at,
                    v.last_seen_at,
                    v.visit_count,
                    v.approximate_country,
                    (
                        SELECT COUNT(*)
                        FROM analytics_events e
                        WHERE e.visitor_id = v.visitor_id AND e.event_type = 'curation_started'
                    ) AS runs_triggered,
                    (
                        SELECT COUNT(*)
                        FROM analytics_events e
                        WHERE e.visitor_id = v.visitor_id AND e.event_type = 'excel_download_clicked'
                    ) AS downloads,
                    (
                        SELECT e.role
                        FROM analytics_events e
                        WHERE
                            e.visitor_id = v.visitor_id
                            AND e.role IS NOT NULL
                            AND e.event_type IN ('role_selected', 'curation_started')
                        ORDER BY e.event_id DESC
                        LIMIT 1
                    ) AS latest_role
                FROM visitors v
                LEFT JOIN users u ON u.user_id = v.linked_user_id
                ORDER BY v.last_seen_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_admin_events(
        self,
        *,
        timeout_seconds: int,
        limit: int = 200,
        event_type: str | None = None,
        visitor_id: str | None = None,
        user_id: str | None = None,
        run_id: str | None = None,
    ) -> list[dict[str, object]]:
        self.close_stale_sessions(timeout_seconds=timeout_seconds)
        conditions: list[str] = []
        params: list[object] = []
        if event_type:
            conditions.append("e.event_type = ?")
            params.append(event_type)
        if visitor_id:
            conditions.append("e.visitor_id = ?")
            params.append(visitor_id)
        if user_id:
            conditions.append("e.user_id = ?")
            params.append(user_id)
        if run_id:
            conditions.append("e.run_id = ?")
            params.append(run_id)
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
            SELECT
                e.event_id,
                e.visitor_id,
                e.session_id,
                e.user_id,
                u.email,
                e.event_type,
                e.page,
                e.domain,
                e.role,
                e.run_id,
                e.metadata_json,
                e.created_at
            FROM analytics_events e
            LEFT JOIN users u ON u.user_id = e.user_id
            {where_clause}
            ORDER BY e.event_id DESC
            LIMIT ?
        """
        params.append(limit)
        with connect(self.database_path) as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
        events = [dict(row) for row in rows]
        for event in events:
            event["metadata"] = _safe_json(str(event.pop("metadata_json")))
        return events
