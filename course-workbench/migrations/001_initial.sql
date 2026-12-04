CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL CHECK (platform IN ('changjiang_yuketang', 'chaoxing')),
    remote_account_key TEXT NOT NULL,
    alias TEXT NOT NULL,
    session_ref TEXT,
    login_status TEXT NOT NULL DEFAULT 'logged_in',
    last_seen_at TEXT,
    UNIQUE (platform, remote_account_key)
);

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    remote_course_id TEXT NOT NULL,
    class_key TEXT NOT NULL,
    name TEXT NOT NULL,
    state TEXT,
    teacher TEXT,
    last_seen_at TEXT NOT NULL,
    UNIQUE (account_id, remote_course_id, class_key)
);

CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    source_kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    raw_type TEXT,
    title TEXT NOT NULL,
    state TEXT,
    starts_at TEXT,
    ends_at TEXT,
    last_seen_at TEXT NOT NULL,
    UNIQUE (course_id, source_kind, source_id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    source_kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    activity_id INTEGER REFERENCES activities(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    due_at TEXT,
    last_seen_at TEXT NOT NULL,
    UNIQUE (course_id, source_kind, source_id)
);

CREATE TABLE IF NOT EXISTS sync_meta (
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    course_key TEXT NOT NULL DEFAULT '',
    resource TEXT NOT NULL,
    last_success_at TEXT,
    last_attempt_at TEXT NOT NULL,
    status TEXT NOT NULL,
    error_code TEXT,
    UNIQUE (account_id, course_key, resource)
);

INSERT OR IGNORE INTO app_meta (key, value) VALUES ('schema_version', '1');
