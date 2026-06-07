from __future__ import annotations

import sqlite3
from pathlib import Path

RUNS_COLUMN_MIGRATIONS: dict[str, str] = {
    "user_id": "TEXT",
    "visitor_id": "TEXT",
    "session_id": "TEXT",
    "phase": "TEXT NOT NULL DEFAULT 'queued'",
    "progress_percent": "INTEGER NOT NULL DEFAULT 0",
    "current_role": "TEXT",
    "jobs_found": "INTEGER NOT NULL DEFAULT 0",
    "urls_visited": "INTEGER NOT NULL DEFAULT 0",
}


def connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def init_db(database_path: Path) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    schema_path = Path(__file__).with_name("schema.sql")
    schema_sql = schema_path.read_text(encoding="utf-8")

    with connect(database_path) as connection:
        connection.executescript(schema_sql)
        _ensure_runs_columns(connection)


def _ensure_runs_columns(connection: sqlite3.Connection) -> None:
    existing_columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(runs)").fetchall()
    }
    for column_name, ddl in RUNS_COLUMN_MIGRATIONS.items():
        if column_name in existing_columns:
            continue
        connection.execute(f"ALTER TABLE runs ADD COLUMN {column_name} {ddl}")
