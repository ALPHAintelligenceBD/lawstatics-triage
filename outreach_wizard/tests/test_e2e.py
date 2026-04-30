"""
End-to-end tests for Outreach Wizard API behavior.
"""
import os
import sys
import sqlite3
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import db as db_module
from fastapi.testclient import TestClient
import app as app_module


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_outreach.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_file)
    db_module.init_db()
    yield db_file


@pytest.fixture
def client():
    return TestClient(app_module.app)


def seed_firm(email="test@lawfirm.com", name="Test Firm", subject="Test Subject", body="Test body text."):
    db_module.insert_test_firm(email, name, subject, body)


def set_send_enabled(client: TestClient, enabled: bool):
    res = client.post("/api/settings/send-enabled", json={"enabled": enabled})
    assert res.status_code == 200
    assert res.json()["enabled"] is enabled


def test_init_db_creates_tables(isolated_db):
    conn = sqlite3.connect(isolated_db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    conn.close()

    assert "firms" in tables
    assert "sent_log" in tables
    assert "skip_log" in tables
    assert "validation_log" in tables
    assert "app_settings" in tables
    assert "safety_block_log" in tables


def test_default_send_toggle_is_false(client):
    res = client.get("/api/settings/send-enabled")
    assert res.status_code == 200
    assert res.json()["enabled"] is False


def test_send_toggle_can_be_updated(client):
    set_send_enabled(client, True)
    res = client.get("/api/settings/send-enabled")
    assert res.status_code == 200
    assert res.json()["enabled"] is True


def test_queue_empty_on_fresh_db(client):
    res = client.get("/api/queue")
    assert res.status_code == 200
    assert res.json() == []


def test_queue_returns_seeded_firm(client):
    seed_firm()
    res = client.get("/api/queue")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["email"] == "test@lawfirm.com"


def test_send_blocked_when_switch_off_and_logged(client, isolated_db, monkeypatch):
    seed_firm()
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    res = client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})
    assert res.status_code == 403

    conn = sqlite3.connect(isolated_db)
    count = conn.execute("SELECT COUNT(*) FROM safety_block_log").fetchone()[0]
    reason = conn.execute("SELECT reason FROM safety_block_log").fetchone()[0]
    conn.close()

    assert count == 1
    assert reason == "send_disabled"


def test_send_blocks_short_subject(client):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    res = client.post(f"/api/send/{firm_id}", json={"subject": "ab", "body": "valid"})
    assert res.status_code == 400
    assert "Subject" in res.json()["detail"]


def test_send_blocks_short_body(client):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    res = client.post(f"/api/send/{firm_id}", json={"subject": "valid", "body": "ab"})
    assert res.status_code == 400
    assert "Body" in res.json()["detail"]


def test_send_success(client, monkeypatch):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    res = client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_send_marks_db_sent(client, isolated_db, monkeypatch):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})

    conn = sqlite3.connect(isolated_db)
    status = conn.execute(
        "SELECT email_status FROM firms WHERE id=?", (firm_id,)
    ).fetchone()[0]
    sent_count = conn.execute("SELECT COUNT(*) FROM sent_log").fetchone()[0]
    conn.close()

    assert status == "sent"
    assert sent_count == 1


def test_send_404_on_unknown_firm(client):
    res = client.post("/api/send/9999", json={"subject": "Hello", "body": "World"})
    assert res.status_code == 404


def test_dedup_prevents_double_send(client, isolated_db, monkeypatch):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    first = client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})
    second = client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})

    assert first.status_code == 200
    assert second.status_code == 409

    conn = sqlite3.connect(isolated_db)
    count = conn.execute("SELECT COUNT(*) FROM sent_log").fetchone()[0]
    conn.close()
    assert count == 1


def test_dedup_across_two_queue_loads(client, isolated_db, monkeypatch):
    seed_firm(email="lawyer@bigfirm.com")
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})

    conn = sqlite3.connect(isolated_db)
    conn.execute("UPDATE firms SET email_status='drafted' WHERE id=?", (firm_id,))
    conn.commit()
    conn.close()

    queue = client.get("/api/queue").json()
    assert queue == []


def test_skip_removes_from_queue(client):
    seed_firm()
    firm_id = client.get("/api/queue").json()[0]["id"]

    res = client.post(f"/api/skip/{firm_id}")
    assert res.status_code == 200
    assert client.get("/api/queue").json() == []


def test_skip_marks_db_skipped(client, isolated_db):
    seed_firm()
    firm_id = client.get("/api/queue").json()[0]["id"]
    client.post(f"/api/skip/{firm_id}")

    conn = sqlite3.connect(isolated_db)
    status = conn.execute(
        "SELECT email_status FROM firms WHERE id=?", (firm_id,)
    ).fetchone()[0]
    skip_rows = conn.execute("SELECT COUNT(*) FROM skip_log").fetchone()[0]
    conn.close()

    assert status == "skipped"
    assert skip_rows == 1


def test_regen_updates_draft(client, isolated_db):
    seed_firm(subject="Old Subject", body="Old body")
    firm_id = client.get("/api/queue").json()[0]["id"]

    res = client.post(f"/api/regen/{firm_id}", json={"subject": "New Subject", "body": "New body text"})
    assert res.status_code == 200

    conn = sqlite3.connect(isolated_db)
    updated = conn.execute(
        "SELECT draft_subject, draft_body FROM firms WHERE id=?", (firm_id,)
    ).fetchone()
    conn.close()

    assert updated[0] == "New Subject"
    assert updated[1] == "New body text"


def test_stats_reflect_actions_and_manual_review(client, isolated_db, monkeypatch):
    seed_firm("a@law.com", "Law A", "Subj A", "Body A")
    seed_firm("b@law.com", "Law B", "Subj B", "Body B")
    seed_firm("c@law.com", "Law C", "Subj C", "Body C")
    seed_firm("review@law.com", "Law Review", "Subj R", "Body R")

    conn = sqlite3.connect(isolated_db)
    conn.execute(
        "UPDATE firms SET context_status='manual_review', email_status='pending' WHERE email='review@law.com'"
    )
    conn.commit()
    conn.close()

    set_send_enabled(client, True)

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    firms = client.get("/api/queue").json()
    by_email = {f["email"]: f for f in firms}

    client.post(f"/api/send/{by_email['a@law.com']['id']}", json={"subject": "Hello", "body": "World"})
    client.post(f"/api/skip/{by_email['b@law.com']['id']}")

    stats = client.get("/api/stats").json()
    assert stats["total"] == 4
    assert stats["sent"] == 1
    assert stats["skipped"] == 1
    assert stats["queued"] == 1
    assert stats["manual_review"] == 1


def test_export_returns_csv(client, monkeypatch):
    seed_firm()
    set_send_enabled(client, True)
    firm_id = client.get("/api/queue").json()[0]["id"]

    monkeypatch.setattr(
        app_module, "send_email",
        lambda to, subj, body: {"success": True, "error": None}
    )

    client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})

    res = client.get("/api/export")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "email" in res.text
    assert "test@lawfirm.com" in res.text


def test_export_safety_blocks_returns_csv(client):
    seed_firm()
    firm_id = client.get("/api/queue").json()[0]["id"]

    client.post(f"/api/send/{firm_id}", json={"subject": "Hello", "body": "World"})

    res = client.get("/api/export/safety-blocks")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "reason" in res.text
    assert "send_disabled" in res.text
