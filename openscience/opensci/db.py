"""SQLite schema, connection helper, password hashing and the simulated clock."""
import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("OPENSCI_DATA") or os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DEFAULT_DB = os.path.join(DATA_DIR, "opensci.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    affiliation TEXT NOT NULL DEFAULT '',
    field TEXT NOT NULL DEFAULT '',
    expertise TEXT NOT NULL DEFAULT '',      -- comma separated keywords
    bio TEXT NOT NULL DEFAULT '',
    pw_hash TEXT NOT NULL,
    is_editor INTEGER NOT NULL DEFAULT 0,
    is_admin INTEGER NOT NULL DEFAULT 0,
    reviewer_opt_in INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    abstract TEXT NOT NULL,
    keywords TEXT NOT NULL,
    field TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    file_name TEXT,
    data_statement TEXT NOT NULL DEFAULT '',
    coi_statement TEXT NOT NULL DEFAULT '',
    coauthors TEXT NOT NULL DEFAULT '',      -- comma separated emails
    author_id INTEGER NOT NULL REFERENCES users(id),
    editor_id INTEGER REFERENCES users(id),
    status TEXT NOT NULL,
    round INTEGER NOT NULL DEFAULT 1,
    triage_report TEXT NOT NULL DEFAULT '',
    doi TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    published_at TEXT
);
CREATE TABLE IF NOT EXISTS invitations (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    reviewer_id INTEGER NOT NULL REFERENCES users(id),
    round INTEGER NOT NULL,
    status TEXT NOT NULL,                    -- invited/accepted/declined/expired/completed
    match_score REAL NOT NULL DEFAULT 0,
    invited_at TEXT NOT NULL,
    respond_by TEXT NOT NULL,
    responded_at TEXT,
    due_at TEXT
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    invitation_id INTEGER NOT NULL REFERENCES invitations(id),
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    reviewer_id INTEGER NOT NULL REFERENCES users(id),
    round INTEGER NOT NULL,
    recommendation TEXT NOT NULL,            -- accept/minor/major/reject
    originality INTEGER NOT NULL,
    rigor INTEGER NOT NULL,
    clarity INTEGER NOT NULL,
    to_author TEXT NOT NULL,
    to_editor TEXT NOT NULL DEFAULT '',
    signed INTEGER NOT NULL DEFAULT 0,
    editor_rating INTEGER,
    submitted_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    round INTEGER NOT NULL,
    editor_id INTEGER REFERENCES users(id),
    decision TEXT NOT NULL,
    letter TEXT NOT NULL DEFAULT '',
    automatic INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER REFERENCES submissions(id),
    actor_id INTEGER REFERENCES users(id),
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    message TEXT NOT NULL,
    link TEXT NOT NULL DEFAULT '/',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS points_ledger (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    delta INTEGER NOT NULL,
    reason TEXT NOT NULL,
    ref_type TEXT,
    ref_id INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS associations (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    association_id INTEGER NOT NULL REFERENCES associations(id),
    conference TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    discount_pct INTEGER NOT NULL,
    points_cost INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS redemptions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    offer_id INTEGER NOT NULL REFERENCES offers(id),
    voucher_code TEXT NOT NULL UNIQUE,
    points INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS likes (
    user_id INTEGER NOT NULL REFERENCES users(id),
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    PRIMARY KEY (user_id, submission_id)
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS follows (
    follower_id INTEGER NOT NULL REFERENCES users(id),
    followee_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (follower_id, followee_id)
);
CREATE TABLE IF NOT EXISTS submission_files (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    kind TEXT NOT NULL,                      -- title_page/manuscript/declarations/cover_letter/supplementary
    round INTEGER NOT NULL,
    file_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    size INTEGER NOT NULL,
    uploaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL DEFAULT '',
    submission_id INTEGER REFERENCES submissions(id),   -- set when the post shares a paper
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_likes (
    user_id INTEGER NOT NULL REFERENCES users(id),
    post_id INTEGER NOT NULL REFERENCES posts(id),
    PRIMARY KEY (user_id, post_id)
);
CREATE TABLE IF NOT EXISTS post_comments (
    id INTEGER PRIMARY KEY,
    post_id INTEGER NOT NULL REFERENCES posts(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def connect(path=None):
    path = path or DEFAULT_DB
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


def _migrate(conn):
    """Add columns introduced after the first version, so existing databases keep working."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(submissions)")}
    for col in ("author_list", "declarations"):
        if col not in cols:
            conn.execute(f"ALTER TABLE submissions ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    from .config import LEGACY_FIELDS
    for old, new in LEGACY_FIELDS.items():
        conn.execute("UPDATE submissions SET field=? WHERE field=?", (new, old))
        conn.execute("UPDATE users SET field=? WHERE field=?", (new, old))
    conn.commit()


# --- simulated clock: lets you jump days ahead to test deadlines ----------------

def clock_offset_days(conn):
    row = conn.execute("SELECT value FROM settings WHERE key='clock_offset_days'").fetchone()
    return int(row["value"]) if row else 0


def advance_clock(conn, days):
    new = clock_offset_days(conn) + int(days)
    conn.execute(
        "INSERT INTO settings(key, value) VALUES('clock_offset_days', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(new),))
    conn.commit()
    return new


def now_dt(conn):
    return datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=clock_offset_days(conn))


def now(conn):
    return now_dt(conn).isoformat()


def parse_ts(s):
    return datetime.fromisoformat(s)


# --- passwords -------------------------------------------------------------------

def hash_password(pw):
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def check_password(pw, stored):
    salt, digest = stored.split("$", 1)
    return secrets.compare_digest(
        hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex(), digest)
