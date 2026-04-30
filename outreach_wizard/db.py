"""
db.py — Database Layer (Single Source of Truth)
================================================

PURPOSE:
    This file handles ALL interactions with the SQLite database (outreach.db).
    Every read, write, and query goes through functions defined here.

WHY THIS IS A SEPARATE FILE:
    - Centralizing SQL in one file prevents scattered queries across the codebase.
    - If the database schema changes, you only fix db.py — not app.py, not tests.
    - It acts as a "gatekeeper" enforcing rules (like deduplication) at the data layer.

DATABASE TABLES:
    - firms:          Master list of all leads + their draft emails + current status
    - sent_log:       Permanent record of every email that was actually sent
    - skip_log:       Record of every firm you chose to skip
    - validation_log: Data quality checks from the Opus validation pipeline
"""
import sqlite3
import os
import json
from datetime import datetime, timezone
from config import DB_PATH


# ══════════════════════════════════════════════════════════════════════════════
# CONNECTION
# ══════════════════════════════════════════════════════════════════════════════

def get_conn() -> sqlite3.Connection:
    """
    Opens a fresh connection to the SQLite database file.

    Configuration details:
    - Row factory: lets us access columns by name (row["email"]) instead of index.
    - WAL mode: allows the app and other tools (like Excel) to read the DB
      simultaneously without "database is locked" errors.
    - Foreign keys: ensures referential integrity (e.g. sent_log.firm_id
      must point to a real row in the firms table).
    """
    # Create the directory for the DB file if it doesn't exist yet
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # Access columns by name
    conn.execute("PRAGMA journal_mode=WAL") # Safe concurrent reads
    conn.execute("PRAGMA foreign_keys=ON")  # Enforce relationships
    return conn


# ══════════════════════════════════════════════════════════════════════════════
# SCHEMA INITIALIZATION
# ══════════════════════════════════════════════════════════════════════════════

def init_db():
    """
    Creates all database tables if they don't already exist.

    Safe to call every time the app starts — if tables exist, nothing happens.
    This is called automatically by app.py on startup.
    """
    conn = get_conn()
    conn.executescript("""

        -- ─────────────────────────────────────────────────────────────────
        -- FIRMS: The master entity table.
        -- Each row = one PI law firm lead imported from your CSV.
        -- ─────────────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS firms (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,

            -- The firm's email address. This is the UNIQUE dedup key.
            -- No two rows can have the same email.
            email          TEXT NOT NULL UNIQUE,

            -- Human-readable name (e.g. "Smith & Associates PI Law")
            display_name   TEXT,

            -- JSON string: all original columns from the raw CSV
            -- (e.g. {"firm_name": "...", "city": "...", "phone": "..."})
            raw_fields     TEXT,

            -- JSON string: enriched/inferred fields added by Codex
            -- (e.g. {"practice_focus": "exclusive_pi", "website": "..."})
            derived_fields TEXT,

            -- The email subject line drafted by the LLM
            draft_subject  TEXT,

            -- The email body drafted by the LLM
            draft_body     TEXT,

            -- 1 if the LLM failed and a fallback template was used instead
            used_fallback  INTEGER DEFAULT 0,

            -- Tracks pipeline progress: pending → codex_done → opus_done
            context_status TEXT DEFAULT 'pending',

            -- Tracks send progress: pending → drafted → sent / skipped
            email_status   TEXT DEFAULT 'pending',

            -- Timestamps for audit trail
            imported_at    TEXT,
            drafted_at     TEXT,
            sent_at        TEXT,
            skipped_at     TEXT
        );

        -- ─────────────────────────────────────────────────────────────────
        -- SENT_LOG: Immutable audit trail of every email sent.
        -- Once a row is here, it NEVER gets deleted or modified.
        -- This is what prevents duplicate sends.
        -- ─────────────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS sent_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            firm_id   INTEGER REFERENCES firms(id),
            email     TEXT NOT NULL,       -- The exact address that was emailed
            subject   TEXT,                -- The exact subject line sent
            body_sent TEXT,                -- The exact body that was sent
            sent_at   TEXT                 -- UTC timestamp
        );

        -- ─────────────────────────────────────────────────────────────────
        -- SKIP_LOG: Record of firms you manually skipped in the UI.
        -- Used for the "skip-revisit" workflow (re-queue skipped firms later).
        -- ─────────────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS skip_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            firm_id    INTEGER REFERENCES firms(id),
            email      TEXT NOT NULL,
            skipped_at TEXT,
            reason     TEXT DEFAULT 'manual',  -- Why it was skipped
            requeued   INTEGER DEFAULT 0       -- 1 if later placed back in queue
        );

        -- ─────────────────────────────────────────────────────────────────
        -- VALIDATION_LOG: Quality checks from the Opus validation stage.
        -- ─────────────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS validation_log (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            firm_id      INTEGER REFERENCES firms(id),
            issues_found TEXT,     -- JSON array of issues Opus flagged
            corrections  TEXT,     -- JSON object of corrections Opus made
            verdict      TEXT,     -- "valid" / "corrected" / "rejected"
            checked_at   TEXT
        );

        -- APP_SETTINGS: Small key/value store for operational toggles.
        CREATE TABLE IF NOT EXISTS app_settings (
            key        TEXT PRIMARY KEY,
            value      TEXT NOT NULL,
            updated_at TEXT
        );

        -- SAFETY_BLOCK_LOG: Audit trail for pre-send safety blocks.
        CREATE TABLE IF NOT EXISTS safety_block_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            firm_id    INTEGER REFERENCES firms(id),
            email      TEXT NOT NULL,
            reason     TEXT NOT NULL,
            blocked_at TEXT
        );
    """)

    # Default safety switch state: sending disabled until user enables it.
    conn.execute(
        """INSERT OR IGNORE INTO app_settings (key, value, updated_at)
           VALUES ('send_enabled', 'false', ?)""",
        (_now(),),
    )
    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _now() -> str:
    """Returns the current UTC time as an ISO-formatted string."""
    return datetime.now(timezone.utc).isoformat()


def _to_bool(value: str | None) -> bool:
    """Converts common string values to bool, defaulting to False."""
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def get_send_enabled() -> bool:
    """Returns whether real sends are currently enabled."""
    conn = get_conn()
    row = conn.execute(
        "SELECT value FROM app_settings WHERE key='send_enabled' LIMIT 1"
    ).fetchone()
    conn.close()
    return _to_bool(row["value"] if row else None)


def set_send_enabled(enabled: bool) -> bool:
    """Persists the send-enabled safety switch."""
    now = _now()
    value = "true" if enabled else "false"
    conn = get_conn()
    conn.execute(
        """INSERT INTO app_settings (key, value, updated_at)
           VALUES ('send_enabled', ?, ?)
           ON CONFLICT(key)
           DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
        (value, now),
    )
    conn.commit()
    conn.close()
    return enabled


# ══════════════════════════════════════════════════════════════════════════════
# QUEUE OPERATIONS — What firms are waiting to be sent?
# ══════════════════════════════════════════════════════════════════════════════

def get_queue() -> list[dict]:
    """
    Returns all firms whose status is 'drafted' AND whose email has never
    appeared in the sent_log.

    WHY THE DOUBLE CHECK:
    The query doesn't just check email_status='drafted'. It also excludes
    any email that exists in sent_log. This means even if someone manually
    resets a firm's status back to 'drafted' (e.g. during a re-import),
    the sent_log prevents it from showing up again. This is the primary
    anti-spam safeguard.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT f.*
        FROM firms f
        WHERE f.email_status = 'drafted'
          AND f.context_status != 'manual_review'
          AND f.email NOT IN (SELECT email FROM sent_log)
        ORDER BY f.id ASC
    """).fetchall()
    conn.close()

    # Convert sqlite3.Row objects into normal Python dicts for JSON serialization
    return [dict(r) for r in rows]


def get_firm(firm_id: int) -> dict | None:
    """
    Fetches a single firm by its database ID.
    Returns None if the ID doesn't exist.
    """
    conn = get_conn()
    row = conn.execute("SELECT * FROM firms WHERE id = ?", (firm_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ══════════════════════════════════════════════════════════════════════════════
# DEDUPLICATION — Has this email already been sent?
# ══════════════════════════════════════════════════════════════════════════════

def is_already_sent(email: str) -> bool:
    """
    Checks the sent_log table to see if we've EVER sent to this address.

    This is called right before the SMTP call in app.py as a "belt and suspenders"
    check. Even if the queue accidentally includes a sent firm, this stops it.

    Returns:
        True  → this email address has been sent to (BLOCK the send)
        False → this email address is clean (ALLOW the send)
    """
    conn = get_conn()
    row = conn.execute(
        "SELECT 1 FROM sent_log WHERE email = ? LIMIT 1", (email,)
    ).fetchone()
    conn.close()
    return row is not None


# ══════════════════════════════════════════════════════════════════════════════
# ACTION HANDLERS — Send, Skip, Edit
# ══════════════════════════════════════════════════════════════════════════════

def mark_sent(firm_id: int, email: str, subject: str, body: str):
    """
    Called AFTER a successful SMTP send. Does two things in one transaction:

    1. Inserts a row into sent_log (the permanent, immutable audit record).
    2. Updates the firm's email_status to 'sent' so it leaves the queue.

    Both operations happen atomically — if one fails, neither is committed.
    """
    now = _now()
    conn = get_conn()

    # Record in the immutable sent_log (this is what the dedup check reads)
    conn.execute(
        """INSERT INTO sent_log (firm_id, email, subject, body_sent, sent_at)
           VALUES (?, ?, ?, ?, ?)""",
        (firm_id, email, subject, body, now),
    )

    # Update the firm's status so it no longer appears in the queue
    conn.execute(
        "UPDATE firms SET email_status='sent', sent_at=? WHERE id=?",
        (now, firm_id),
    )

    conn.commit()
    conn.close()


def mark_skipped(firm_id: int, email: str, reason: str = "manual"):
    """
    Called when the user presses Skip (S) in the UI.

    1. Inserts a row into skip_log for audit trail.
    2. Updates the firm's email_status to 'skipped' so it leaves the queue.

    The firm can later be re-queued by the skip-revisit prompt.
    """
    now = _now()
    conn = get_conn()

    conn.execute(
        """INSERT INTO skip_log (firm_id, email, skipped_at, reason)
           VALUES (?, ?, ?, ?)""",
        (firm_id, email, now, reason),
    )

    conn.execute(
        "UPDATE firms SET email_status='skipped', skipped_at=? WHERE id=?",
        (now, firm_id),
    )

    conn.commit()
    conn.close()


def update_draft(firm_id: int, subject: str, body: str):
    """
    Saves inline edits from the UI (when user modifies the subject/body
    and clicks Save Edits or presses R).
    """
    conn = get_conn()
    conn.execute(
        "UPDATE firms SET draft_subject=?, draft_body=? WHERE id=?",
        (subject, body, firm_id),
    )
    conn.commit()
    conn.close()


def log_safety_block(firm_id: int, email: str, reason: str):
    """Writes a blocked send attempt to the safety log."""
    conn = get_conn()
    conn.execute(
        """INSERT INTO safety_block_log (firm_id, email, reason, blocked_at)
           VALUES (?, ?, ?, ?)""",
        (firm_id, email, reason, _now()),
    )
    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# STATISTICS — Dashboard numbers
# ══════════════════════════════════════════════════════════════════════════════

def get_stats() -> dict:
    """
    Computes live counts from the database for the header bar in the UI.
    Returns: { total, sent, skipped, queued }
    """
    conn = get_conn()

    total   = conn.execute("SELECT COUNT(*) FROM firms").fetchone()[0]
    sent    = conn.execute("SELECT COUNT(*) FROM sent_log").fetchone()[0]
    skipped = conn.execute(
        "SELECT COUNT(*) FROM firms WHERE email_status='skipped'"
    ).fetchone()[0]
    queued  = conn.execute("""
        SELECT COUNT(*) FROM firms
        WHERE email_status='drafted'
          AND context_status!='manual_review'
          AND email NOT IN (SELECT email FROM sent_log)
    """).fetchone()[0]
    manual_review = conn.execute(
        "SELECT COUNT(*) FROM firms WHERE context_status='manual_review'"
    ).fetchone()[0]

    conn.close()
    return {
        "total": total,
        "sent": sent,
        "skipped": skipped,
        "queued": queued,
        "manual_review": manual_review,
    }


# ══════════════════════════════════════════════════════════════════════════════
# EXPORT — Download sent history as CSV
# ══════════════════════════════════════════════════════════════════════════════

def export_sent_log() -> list[dict]:
    """
    Returns all sent_log records joined with firm names, for CSV export.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT s.id, s.email, s.subject, s.body_sent, s.sent_at,
               f.display_name
        FROM sent_log s
        LEFT JOIN firms f ON s.firm_id = f.id
        ORDER BY s.sent_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def export_safety_block_log() -> list[dict]:
    """Returns all safety-block rows for CSV export."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT s.id, s.email, s.reason, s.blocked_at, s.firm_id,
               f.display_name
        FROM safety_block_log s
        LEFT JOIN firms f ON s.firm_id = f.id
        ORDER BY s.blocked_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ══════════════════════════════════════════════════════════════════════════════
# TEST UTILITY — Used only by pytest
# ══════════════════════════════════════════════════════════════════════════════

def insert_test_firm(email: str, name: str, subject: str, body: str):
    """
    Inserts a fake firm directly into the database for testing purposes.
    This bypasses Stages 1 & 2 (Codex/Opus) so tests can run independently.

    ONLY called from tests/test_e2e.py. Never used in production.
    """
    now = _now()
    conn = get_conn()
    conn.execute(
        """INSERT OR IGNORE INTO firms
           (email, display_name, raw_fields, derived_fields,
            draft_subject, draft_body, context_status, email_status,
            imported_at, drafted_at)
           VALUES (?, ?, ?, ?, ?, ?, 'opus_done', 'drafted', ?, ?)""",
        (
            email, name,
            json.dumps({"email": email, "name": name}),
            json.dumps({"practice_focus": "exclusive_pi"}),
            subject, body, now, now,
        ),
    )
    conn.commit()
    conn.close()
