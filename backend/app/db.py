"""SQLite storage. One file, no server: chosen for the hackathon deadline.

Tables are created on startup. Swap for PostgreSQL later by replacing this module.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'teacher')),
    display_name TEXT NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS student_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    grade INTEGER NOT NULL CHECK (grade IN (7, 8, 9)),
    interest TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    difficult_topics TEXT NOT NULL DEFAULT '[]',
    diagnostic_done INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY,
    sub_strand_id TEXT NOT NULL,
    personalisation_key TEXT NOT NULL,
    content TEXT NOT NULL,
    outcome_ids TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'rejected')),
    source TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    parent_id INTEGER REFERENCES resources(id),
    warnings TEXT NOT NULL DEFAULT '[]',
    created_by INTEGER REFERENCES users(id),
    reviewed_by INTEGER REFERENCES users(id),
    review_note TEXT,
    created_at TEXT NOT NULL,
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_resources_lookup ON resources(sub_strand_id, personalisation_key, status);
CREATE TABLE IF NOT EXISTS resource_events (
    id INTEGER PRIMARY KEY,
    resource_id INTEGER NOT NULL REFERENCES resources(id),
    user_id INTEGER REFERENCES users(id),
    event TEXT NOT NULL CHECK (event IN ('generated', 'reused')),
    is_simulated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    sub_strand_id TEXT,
    resource_id INTEGER REFERENCES resources(id),
    kind TEXT NOT NULL CHECK (kind IN ('diagnostic', 'quiz')),
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    detail TEXT NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
-- ---------- learning companion: learner model and memory ----------
CREATE TABLE IF NOT EXISTS knowledge_state (
    user_id INTEGER NOT NULL REFERENCES users(id),
    outcome_id TEXT NOT NULL,
    sub_strand_id TEXT NOT NULL,
    alpha REAL NOT NULL DEFAULT 1,      -- Beta(alpha, beta): weighted successes + 1
    beta REAL NOT NULL DEFAULT 1,       -- weighted failures + 1
    evidence INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, outcome_id)
);
CREATE TABLE IF NOT EXISTS misconception_catalogue (
    id TEXT PRIMARY KEY,
    sub_strand_id TEXT NOT NULL,
    outcome_id TEXT NOT NULL,
    description TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}',     -- signals, probe, fixes
    status TEXT NOT NULL CHECK (status IN ('approved', 'proposed', 'rejected')),
    source TEXT NOT NULL,                -- 'team' or 'ai'
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learner_misconceptions (
    user_id INTEGER NOT NULL REFERENCES users(id),
    misconception_id TEXT NOT NULL REFERENCES misconception_catalogue(id),
    status TEXT NOT NULL CHECK (status IN ('suspected', 'confirmed', 'resolved')),
    signals INTEGER NOT NULL DEFAULT 0,      -- wrong answers pointing to this misconception
    counter INTEGER NOT NULL DEFAULT 0,      -- wrong answers where its option was there but another was chosen
    correct_since INTEGER NOT NULL DEFAULT 0,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    PRIMARY KEY (user_id, misconception_id)
);
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    category TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('stated', 'observed', 'inferred')),
    sub_strand_id TEXT,
    statement TEXT NOT NULL,
    test TEXT,                           -- what evidence would contradict it
    evidence TEXT NOT NULL DEFAULT '[]',
    confidence REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'supported', 'contradicted', 'expired', 'rejected_by_learner')),
    created_at TEXT NOT NULL,
    last_observed TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS interventions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    resource_id INTEGER,
    sub_strand_id TEXT NOT NULL,
    outcome_id TEXT NOT NULL,
    action TEXT NOT NULL,
    approach TEXT,
    misconception_id TEXT,
    mastery_before REAL,
    answers INTEGER NOT NULL DEFAULT 0,
    score_sum REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('open', 'helped', 'no_change', 'unclear')),
    created_at TEXT NOT NULL,
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    resource_id INTEGER,
    sub_strand_id TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS companion_messages (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    resource_id INTEGER,
    role TEXT NOT NULL CHECK (role IN ('learner', 'companion')),
    text TEXT NOT NULL,
    meta TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS companion_items (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    resource_id INTEGER,
    outcome_id TEXT NOT NULL,
    item TEXT NOT NULL,                  -- question, options, answer_index, option_misconceptions
    intervention_id INTEGER,
    answered INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS guardian_consent (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    recorded_by INTEGER,                 -- the teacher who recorded the signed form; NULL for demo accounts
    note TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_usage (
    day TEXT PRIMARY KEY,
    calls INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS safeguarding_alerts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    category TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged')),
    created_at TEXT NOT NULL,
    acknowledged_by INTEGER,
    acknowledged_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    actor_id INTEGER,
    action TEXT NOT NULL,
    target TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS practice_events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    resource_id INTEGER NOT NULL REFERENCES resources(id),
    sub_strand_id TEXT NOT NULL,
    step INTEGER NOT NULL,
    attempts INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outcome_mastery (
    user_id INTEGER NOT NULL REFERENCES users(id),
    outcome_id TEXT NOT NULL,
    sub_strand_id TEXT NOT NULL,
    mastery REAL NOT NULL,
    correct INTEGER NOT NULL DEFAULT 0,
    answered INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, outcome_id)
);
CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    sub_strand_id TEXT NOT NULL,
    resource_id INTEGER REFERENCES resources(id),
    started_at TEXT NOT NULL,
    seconds INTEGER NOT NULL DEFAULT 0,
    is_simulated INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_study_user ON study_sessions(user_id, started_at);
CREATE TABLE IF NOT EXISTS funder_briefs (
    code TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (code, prompt_version)
);
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY,
    teacher_id INTEGER NOT NULL REFERENCES users(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    sub_strand_id TEXT NOT NULL,
    note TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
    created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


_conn: sqlite3.Connection | None = None


def _migrate(conn: sqlite3.Connection) -> None:
    """Add columns introduced after the first release to databases created earlier."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(student_profiles)")}
    if "interests" not in cols:
        conn.execute("ALTER TABLE student_profiles ADD COLUMN interests TEXT NOT NULL DEFAULT '[]'")
    if "avatar" not in cols:
        conn.execute("ALTER TABLE student_profiles ADD COLUMN avatar TEXT")
    lmcols = {r[1] for r in conn.execute("PRAGMA table_info(learner_misconceptions)")}
    if lmcols and "counter" not in lmcols:
        conn.execute("ALTER TABLE learner_misconceptions ADD COLUMN counter INTEGER NOT NULL DEFAULT 0")
    ucols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
    if "safeguarding_lead" not in ucols:
        conn.execute("ALTER TABLE users ADD COLUMN safeguarding_lead INTEGER NOT NULL DEFAULT 0")
    conn.commit()


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = connect()
        _conn.executescript(SCHEMA)
        _migrate(_conn)
    return _conn


def use_connection(conn: sqlite3.Connection) -> None:
    """Point the app at a given connection (used by tests)."""
    global _conn
    conn.executescript(SCHEMA)
    _migrate(conn)
    _conn = conn


@contextmanager
def tx():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def row_to_dict(row: sqlite3.Row | None, json_fields: tuple[str, ...] = ()) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for f in json_fields:
        if f in d and isinstance(d[f], str):
            d[f] = json.loads(d[f])
    return d
