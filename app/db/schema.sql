CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    request_json TEXT NOT NULL,
    user_id TEXT,
    visitor_id TEXT,
    session_id TEXT,
    status TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT 'queued',
    progress_percent INTEGER NOT NULL DEFAULT 0,
    current_role TEXT,
    jobs_found INTEGER NOT NULL DEFAULT 0,
    urls_visited INTEGER NOT NULL DEFAULT 0,
    export_path TEXT,
    error_message TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    hash_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    UNIQUE (run_id, hash_id)
);

CREATE TABLE IF NOT EXISTS run_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    stage TEXT NOT NULL,
    url TEXT,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    google_sub TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    display_name TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS visitors (
    visitor_id TEXT PRIMARY KEY,
    linked_user_id TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    visit_count INTEGER NOT NULL DEFAULT 1,
    approximate_country TEXT,
    approximate_region TEXT,
    approximate_city TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    visitor_id TEXT NOT NULL,
    user_id TEXT,
    started_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    ended_at TEXT,
    duration_seconds INTEGER,
    entry_path TEXT,
    exit_path TEXT,
    approximate_country TEXT,
    approximate_region TEXT,
    approximate_city TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    user_id TEXT,
    event_type TEXT NOT NULL,
    page TEXT,
    domain TEXT,
    role TEXT,
    run_id TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_google_sub ON users (google_sub);
CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);
CREATE INDEX IF NOT EXISTS idx_visitors_linked_user_id ON visitors (linked_user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_visitor_started_at ON sessions (visitor_id, started_at);
CREATE INDEX IF NOT EXISTS idx_analytics_events_created_at ON analytics_events (created_at);
CREATE INDEX IF NOT EXISTS idx_analytics_events_event_created_at ON analytics_events (event_type, created_at);
CREATE INDEX IF NOT EXISTS idx_analytics_events_visitor_created_at ON analytics_events (visitor_id, created_at);
CREATE INDEX IF NOT EXISTS idx_analytics_events_user_created_at ON analytics_events (user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_analytics_events_run_created_at ON analytics_events (run_id, created_at);
