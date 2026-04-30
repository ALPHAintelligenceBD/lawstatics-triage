"""SQLite persistence layer for Outreach Wizard V2."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from owv2.config import V2_DB_PATH


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    db_dir = os.path.dirname(V2_DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(V2_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS senders (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT NOT NULL,
            from_name    TEXT NOT NULL,
            from_email   TEXT NOT NULL,
            smtp_host    TEXT NOT NULL,
            smtp_port    INTEGER NOT NULL,
            smtp_user    TEXT NOT NULL,
            secret_token TEXT NOT NULL,
            use_tls      INTEGER NOT NULL DEFAULT 1,
            is_active    INTEGER NOT NULL DEFAULT 1,
            created_at   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS campaign_runs (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            run_name         TEXT,
            sender_id        INTEGER NOT NULL REFERENCES senders(id),
            status           TEXT NOT NULL DEFAULT 'validated',
            confirmed        INTEGER NOT NULL DEFAULT 0,
            cadence_min_sec  INTEGER NOT NULL,
            cadence_max_sec  INTEGER NOT NULL,
            daily_cap        INTEGER NOT NULL,
            total_rows       INTEGER NOT NULL DEFAULT 0,
            valid_rows       INTEGER NOT NULL DEFAULT 0,
            pass_rows        INTEGER NOT NULL DEFAULT 0,
            fail_rows        INTEGER NOT NULL DEFAULT 0,
            blocked_rows     INTEGER NOT NULL DEFAULT 0,
            queued_rows      INTEGER NOT NULL DEFAULT 0,
            sending_rows     INTEGER NOT NULL DEFAULT 0,
            sent_rows        INTEGER NOT NULL DEFAULT 0,
            failed_rows      INTEGER NOT NULL DEFAULT 0,
            started_at       TEXT,
            completed_at     TEXT,
            stop_reason      TEXT,
            created_at       TEXT NOT NULL,
            updated_at       TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS leads (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id         INTEGER NOT NULL REFERENCES campaign_runs(id) ON DELETE CASCADE,
            first_name     TEXT,
            email          TEXT NOT NULL,
            context_bundle TEXT,
            draft_subject  TEXT,
            draft_body     TEXT,
            sources        TEXT,
            review_status  TEXT,
            review_summary TEXT,
            status         TEXT NOT NULL,
            error_text     TEXT,
            attempt_count  INTEGER NOT NULL DEFAULT 0,
            last_attempt_at TEXT,
            sent_at        TEXT,
            created_at     TEXT NOT NULL,
            updated_at     TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS send_attempts (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id        INTEGER NOT NULL REFERENCES campaign_runs(id) ON DELETE CASCADE,
            lead_id       INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
            sender_id     INTEGER NOT NULL REFERENCES senders(id),
            attempt_no    INTEGER NOT NULL,
            status        TEXT NOT NULL,
            error_type    TEXT,
            error_message TEXT,
            smtp_response TEXT,
            created_at    TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id        INTEGER NOT NULL REFERENCES campaign_runs(id) ON DELETE CASCADE,
            lead_id       INTEGER REFERENCES leads(id) ON DELETE CASCADE,
            event_type    TEXT NOT NULL,
            event_payload TEXT,
            created_at    TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS source_evidence (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id     INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
            url         TEXT NOT NULL,
            snippet     TEXT,
            created_at  TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_leads_run_status ON leads(run_id, status);
        CREATE INDEX IF NOT EXISTS idx_attempts_run ON send_attempts(run_id);
        CREATE INDEX IF NOT EXISTS idx_evidence_lead ON source_evidence(lead_id);
        """
    )
    conn.commit()
    conn.close()


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def create_sender(
    *,
    name: str,
    from_name: str,
    from_email: str,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    secret_token: str,
    use_tls: bool,
    is_active: bool = True,
) -> dict[str, Any]:
    ts = now_utc()
    conn = get_conn()
    cur = conn.execute(
        """
        INSERT INTO senders
        (name, from_name, from_email, smtp_host, smtp_port, smtp_user, secret_token, use_tls, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            name.strip(),
            from_name.strip(),
            from_email.strip(),
            smtp_host.strip(),
            int(smtp_port),
            smtp_user.strip(),
            secret_token,
            1 if use_tls else 0,
            1 if is_active else 0,
            ts,
            ts,
        ),
    )
    sender_id = cur.lastrowid
    conn.commit()
    row = conn.execute(
        """
        SELECT id, name, from_name, from_email, smtp_host, smtp_port, smtp_user, use_tls, is_active, created_at, updated_at
        FROM senders WHERE id=?
        """,
        (sender_id,),
    ).fetchone()
    conn.close()
    return dict(row)


def list_senders() -> list[dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, name, from_name, from_email, smtp_host, smtp_port, smtp_user, use_tls, is_active, created_at, updated_at
        FROM senders ORDER BY id ASC
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_sender(sender_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM senders WHERE id=?", (sender_id,)).fetchone()
    conn.close()
    return _row_to_dict(row)


def create_campaign_run(
    *,
    run_name: str | None,
    sender_id: int,
    cadence_min_sec: int,
    cadence_max_sec: int,
    daily_cap: int,
    total_rows: int,
    valid_rows: int,
    pass_rows: int,
    fail_rows: int,
    blocked_rows: int,
    queued_rows: int,
) -> int:
    ts = now_utc()
    conn = get_conn()
    cur = conn.execute(
        """
        INSERT INTO campaign_runs
        (run_name, sender_id, status, confirmed, cadence_min_sec, cadence_max_sec, daily_cap,
         total_rows, valid_rows, pass_rows, fail_rows, blocked_rows, queued_rows,
         sending_rows, sent_rows, failed_rows, created_at, updated_at)
        VALUES (?, ?, 'validated', 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            run_name.strip() if run_name else None,
            sender_id,
            int(cadence_min_sec),
            int(cadence_max_sec),
            int(daily_cap),
            int(total_rows),
            int(valid_rows),
            int(pass_rows),
            int(fail_rows),
            int(blocked_rows),
            int(queued_rows),
            ts,
            ts,
        ),
    )
    run_id = cur.lastrowid
    conn.commit()
    conn.close()
    return int(run_id)


def insert_lead(
    *,
    run_id: int,
    first_name: str,
    email: str,
    context_bundle: str,
    draft_subject: str,
    draft_body: str,
    sources: str,
    review_status: str,
    review_summary: str,
    status: str,
    error_text: str | None = None,
) -> int:
    ts = now_utc()
    conn = get_conn()
    cur = conn.execute(
        """
        INSERT INTO leads
        (run_id, first_name, email, context_bundle, draft_subject, draft_body, sources,
         review_status, review_summary, status, error_text, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            first_name,
            email,
            context_bundle,
            draft_subject,
            draft_body,
            sources,
            review_status,
            review_summary,
            status,
            error_text,
            ts,
            ts,
        ),
    )
    lead_id = cur.lastrowid
    conn.commit()
    conn.close()
    return int(lead_id)


def insert_source_evidence(lead_id: int, urls: list[str]) -> None:
    if not urls:
        return
    ts = now_utc()
    clean_urls = [u.strip() for u in urls if u.strip()]
    if not clean_urls:
        return
    conn = get_conn()
    conn.executemany(
        "INSERT INTO source_evidence (lead_id, url, snippet, created_at) VALUES (?, ?, ?, ?)",
        [(lead_id, url, None, ts) for url in clean_urls],
    )
    conn.commit()
    conn.close()


def add_audit_event(run_id: int, event_type: str, payload: dict[str, Any] | None = None, lead_id: int | None = None) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO audit_events (run_id, lead_id, event_type, event_payload, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (run_id, lead_id, event_type, json.dumps(payload or {}), now_utc()),
    )
    conn.commit()
    conn.close()


def get_run(run_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM campaign_runs WHERE id=?", (run_id,)).fetchone()
    conn.close()
    return _row_to_dict(row)


def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT r.*, s.name AS sender_name, s.from_email AS sender_email
        FROM campaign_runs r
        JOIN senders s ON s.id = r.sender_id
        ORDER BY r.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_run_confirmed(run_id: int, confirmed: bool, status: str) -> None:
    conn = get_conn()
    conn.execute(
        "UPDATE campaign_runs SET confirmed=?, status=?, updated_at=? WHERE id=?",
        (1 if confirmed else 0, status, now_utc(), run_id),
    )
    conn.commit()
    conn.close()


def set_run_status(run_id: int, status: str, stop_reason: str | None = None) -> None:
    conn = get_conn()
    now = now_utc()
    completed_at = now if status in {"completed", "stopped", "failed"} else None
    started_at = now if status == "running" else None
    if started_at:
        conn.execute(
            """
            UPDATE campaign_runs
            SET status=?, stop_reason=?, started_at=COALESCE(started_at, ?), completed_at=NULL, updated_at=?
            WHERE id=?
            """,
            (status, stop_reason, started_at, now, run_id),
        )
    else:
        conn.execute(
            """
            UPDATE campaign_runs
            SET status=?, stop_reason=?, completed_at=COALESCE(?, completed_at), updated_at=?
            WHERE id=?
            """,
            (status, stop_reason, completed_at, now, run_id),
        )
    conn.commit()
    conn.close()


def reset_sending_to_queued(run_id: int) -> None:
    conn = get_conn()
    conn.execute(
        "UPDATE leads SET status='queued', updated_at=? WHERE run_id=? AND status='sending'",
        (now_utc(), run_id),
    )
    conn.commit()
    conn.close()


def refresh_run_counters(run_id: int) -> dict[str, int]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT status, COUNT(*) AS c FROM leads WHERE run_id=? GROUP BY status",
        (run_id,),
    ).fetchall()
    by_status = {r["status"]: int(r["c"]) for r in rows}
    queued = by_status.get("queued", 0)
    sending = by_status.get("sending", 0)
    sent = by_status.get("sent", 0)
    failed_final = by_status.get("failed_final", 0)
    blocked = by_status.get("blocked_schema", 0) + by_status.get("blocked_review_fail", 0)
    conn.execute(
        """
        UPDATE campaign_runs
        SET queued_rows=?, sending_rows=?, sent_rows=?, failed_rows=?, blocked_rows=?, updated_at=?
        WHERE id=?
        """,
        (queued, sending, sent, failed_final, blocked, now_utc(), run_id),
    )
    conn.commit()
    conn.close()
    return {
        "queued_rows": queued,
        "sending_rows": sending,
        "sent_rows": sent,
        "failed_rows": failed_final,
        "blocked_rows": blocked,
    }


def claim_next_queued_lead(run_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM leads WHERE run_id=? AND status='queued' ORDER BY id ASC LIMIT 1",
            (run_id,),
        ).fetchone()
        if row is None:
            conn.commit()
            return None
        conn.execute(
            "UPDATE leads SET status='sending', updated_at=? WHERE id=?",
            (now_utc(), row["id"]),
        )
        conn.commit()
        return dict(row)
    finally:
        conn.close()


def requeue_lead(lead_id: int, error_text: str | None, increment_attempt: bool = True) -> None:
    conn = get_conn()
    if increment_attempt:
        conn.execute(
            """
            UPDATE leads
            SET status='queued',
                error_text=?,
                attempt_count=attempt_count+1,
                last_attempt_at=?,
                updated_at=?
            WHERE id=?
            """,
            (error_text, now_utc(), now_utc(), lead_id),
        )
    else:
        conn.execute(
            "UPDATE leads SET status='queued', error_text=?, updated_at=? WHERE id=?",
            (error_text, now_utc(), lead_id),
        )
    conn.commit()
    conn.close()


def mark_lead_sent(lead_id: int) -> None:
    ts = now_utc()
    conn = get_conn()
    conn.execute(
        """
        UPDATE leads
        SET status='sent',
            error_text=NULL,
            attempt_count=attempt_count+1,
            last_attempt_at=?,
            sent_at=?,
            updated_at=?
        WHERE id=?
        """,
        (ts, ts, ts, lead_id),
    )
    conn.commit()
    conn.close()


def mark_lead_failed_final(lead_id: int, error_text: str) -> None:
    ts = now_utc()
    conn = get_conn()
    conn.execute(
        """
        UPDATE leads
        SET status='failed_final',
            error_text=?,
            attempt_count=attempt_count+1,
            last_attempt_at=?,
            updated_at=?
        WHERE id=?
        """,
        (error_text, ts, ts, lead_id),
    )
    conn.commit()
    conn.close()


def mark_lead_failed_retryable(lead_id: int, error_text: str) -> None:
    ts = now_utc()
    conn = get_conn()
    conn.execute(
        """
        UPDATE leads
        SET status='failed_retryable',
            error_text=?,
            attempt_count=attempt_count+1,
            last_attempt_at=?,
            updated_at=?
        WHERE id=?
        """,
        (error_text, ts, ts, lead_id),
    )
    conn.commit()
    conn.close()


def get_lead(lead_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.close()
    return _row_to_dict(row)


def insert_send_attempt(
    *,
    run_id: int,
    lead_id: int,
    sender_id: int,
    attempt_no: int,
    status: str,
    error_type: str | None = None,
    error_message: str | None = None,
    smtp_response: str | None = None,
) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO send_attempts
        (run_id, lead_id, sender_id, attempt_no, status, error_type, error_message, smtp_response, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            lead_id,
            sender_id,
            attempt_no,
            status,
            error_type,
            error_message,
            smtp_response,
            now_utc(),
        ),
    )
    conn.commit()
    conn.close()


def count_sender_success_today(sender_id: int, ymd: str) -> int:
    conn = get_conn()
    row = conn.execute(
        """
        SELECT COUNT(*) AS c
        FROM send_attempts
        WHERE sender_id=? AND status='success' AND substr(created_at, 1, 10)=?
        """,
        (sender_id, ymd),
    ).fetchone()
    conn.close()
    return int(row["c"])


def get_run_attempts(run_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT a.*, l.email, l.first_name
        FROM send_attempts a
        JOIN leads l ON l.id = a.lead_id
        WHERE a.run_id=?
        ORDER BY a.id ASC
        """,
        (run_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_validation_report(run_id: int) -> dict[str, Any]:
    conn = get_conn()
    run_row = conn.execute("SELECT * FROM campaign_runs WHERE id=?", (run_id,)).fetchone()
    if run_row is None:
        conn.close()
        return {}

    blocked = conn.execute(
        """
        SELECT id, email, status, error_text, review_status, review_summary
        FROM leads
        WHERE run_id=? AND status IN ('blocked_schema', 'blocked_review_fail')
        ORDER BY id ASC
        LIMIT 200
        """,
        (run_id,),
    ).fetchall()
    conn.close()
    return {
        "run": dict(run_row),
        "blocked_rows": [dict(r) for r in blocked],
    }


def get_export_rows(run_id: int) -> list[dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT
            l.id AS lead_id,
            l.first_name,
            l.email,
            l.review_status,
            l.review_summary,
            l.status AS lead_status,
            l.sent_at,
            l.attempt_count,
            l.error_text,
            r.id AS run_id,
            r.run_name,
            s.from_email AS sender_email
        FROM leads l
        JOIN campaign_runs r ON r.id = l.run_id
        JOIN senders s ON s.id = r.sender_id
        WHERE l.run_id=?
        ORDER BY l.id ASC
        """,
        (run_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

