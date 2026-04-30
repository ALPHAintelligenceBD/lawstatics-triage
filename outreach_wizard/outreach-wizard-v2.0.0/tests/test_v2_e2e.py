import io
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _reload_app(tmp_db: Path, monkeypatch):
    monkeypatch.setenv("V2_DB_PATH", str(tmp_db))
    monkeypatch.setenv("V2_TEST_MODE", "true")

    to_clear = [name for name in list(sys.modules.keys()) if name.startswith("owv2")]
    for name in to_clear:
        sys.modules.pop(name, None)

    import owv2.api as api_module  # noqa: WPS433

    return api_module


@pytest.fixture()
def test_client(tmp_path, monkeypatch):
    api_module = _reload_app(tmp_path / "v2_test.db", monkeypatch)
    with TestClient(api_module.app) as client:
        yield client, api_module


def _csv_bytes(headers, rows):
    output = io.StringIO()
    output.write(",".join(headers) + "\n")
    for row in rows:
        output.write(",".join(row) + "\n")
    return output.getvalue().encode("utf-8")


def _create_sender(client: TestClient):
    res = client.post(
        "/api/v2/senders",
        json={
            "name": "Primary Mailbox",
            "from_name": "Alice Sender",
            "from_email": "alice@example.com",
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_user": "alice@example.com",
            "smtp_password": "secret-pass",
            "use_tls": True,
            "is_active": True,
        },
    )
    assert res.status_code == 200
    return res.json()["id"]


def _wait_for_status(client: TestClient, run_id: int, target: str, timeout: float = 5.0):
    start = time.time()
    while time.time() - start < timeout:
        res = client.get(f"/api/v2/runs/{run_id}/status")
        assert res.status_code == 200
        run = res.json()["run"]
        if run["status"] == target:
            return run
        time.sleep(0.02)
    raise AssertionError(f"Run {run_id} did not reach status {target}.")


def test_sender_create_and_list(test_client):
    client, _ = test_client
    sender_id = _create_sender(client)
    res = client.get("/api/v2/senders")
    assert res.status_code == 200
    senders = res.json()
    assert any(s["id"] == sender_id for s in senders)


def test_import_blocks_missing_required_columns(test_client):
    client, _ = test_client
    sender_id = _create_sender(client)
    headers = ["first_name", "email", "context_bundle"]  # intentionally incomplete
    rows = [["Amy", "amy@firm.com", "ctx"]]
    csv_data = _csv_bytes(headers, rows)

    res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id)},
        files={"file": ("bad.csv", csv_data, "text/csv")},
    )
    assert res.status_code == 400
    assert "Missing required columns" in res.text


def test_import_validation_gates_fail_and_invalid_rows(test_client):
    client, _ = test_client
    sender_id = _create_sender(client)

    headers = [
        "first_name",
        "email",
        "context_bundle",
        "draft_subject",
        "draft_body",
        "review_status",
        "review_summary",
        "sources",
    ]
    rows = [
        ["Amy", "amy@firm.com", "ctx1", "Hello Amy", "Body 1", "pass", "good", "https://example.com/a"],
        ["Bob", "bob@firm.com", "ctx2", "Hello Bob", "Body 2", "fail", "bad context", "https://example.com/b"],
        ["Nope", "not-an-email", "ctx3", "Hi", "Body 3", "pass", "bad email", "https://example.com/c"],
    ]
    csv_data = _csv_bytes(headers, rows)

    res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id), "run_name": "validation-run"},
        files={"file": ("stage2.csv", csv_data, "text/csv")},
    )
    assert res.status_code == 200
    payload = res.json()
    run_id = payload["run_id"]
    assert payload["metrics"]["queued_rows"] == 1
    assert payload["metrics"]["blocked_rows"] == 2

    val = client.get(f"/api/v2/runs/{run_id}/validation")
    assert val.status_code == 200
    blocked = val.json()["blocked_rows"]
    assert len(blocked) == 2
    assert any(r["status"] == "blocked_review_fail" for r in blocked)
    assert any(r["status"] == "blocked_schema" for r in blocked)


def test_confirm_and_send_success_run(test_client):
    client, api_module = test_client
    sender_id = _create_sender(client)

    headers = [
        "first_name",
        "email",
        "context_bundle",
        "draft_subject",
        "draft_body",
        "review_status",
        "review_summary",
        "sources",
    ]
    rows = [["Amy", "amy@firm.com", "ctx", "Hello Amy", "Body text", "pass", "looks good", "https://example.com/a"]]
    csv_data = _csv_bytes(headers, rows)
    import_res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id), "run_name": "happy-path"},
        files={"file": ("stage2.csv", csv_data, "text/csv")},
    )
    run_id = import_res.json()["run_id"]

    confirm_res = client.post(f"/api/v2/runs/{run_id}/confirm")
    assert confirm_res.status_code == 200

    class FakeSendResult:
        success = True
        error_type = None
        error_message = None
        smtp_response = "ok"

    def fake_send(**kwargs):
        return FakeSendResult()

    api_module.worker_manager._send_fn = fake_send
    start_res = client.post(f"/api/v2/runs/{run_id}/start")
    assert start_res.status_code == 200

    run = _wait_for_status(client, run_id, "completed")
    assert run["sent_rows"] == 1
    assert run["failed_rows"] == 0

    attempts = client.get(f"/api/v2/runs/{run_id}/attempts").json()
    assert len(attempts) == 1
    assert attempts[0]["status"] == "success"


def test_retry_then_final_fail_and_continue(test_client):
    client, api_module = test_client
    sender_id = _create_sender(client)

    headers = [
        "first_name",
        "email",
        "context_bundle",
        "draft_subject",
        "draft_body",
        "review_status",
        "review_summary",
        "sources",
    ]
    rows = [
        ["Fail", "fail@firm.com", "ctx", "Hello", "Body", "pass", "ok", "https://example.com/1"],
        ["Pass", "pass@firm.com", "ctx", "Hello", "Body", "pass", "ok", "https://example.com/2"],
    ]
    csv_data = _csv_bytes(headers, rows)
    import_res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id), "run_name": "retry-run"},
        files={"file": ("stage2.csv", csv_data, "text/csv")},
    )
    run_id = import_res.json()["run_id"]
    client.post(f"/api/v2/runs/{run_id}/confirm")

    class FakeResult:
        def __init__(self, success, error_type=None):
            self.success = success
            self.error_type = error_type
            self.error_message = "temp-fail" if not success else None
            self.smtp_response = "ok" if success else None

    def fake_send(**kwargs):
        if kwargs["to_email"] == "fail@firm.com":
            return FakeResult(False, "connection")
        return FakeResult(True)

    api_module.worker_manager._send_fn = fake_send
    client.post(f"/api/v2/runs/{run_id}/start")

    run = _wait_for_status(client, run_id, "completed")
    assert run["failed_rows"] == 1
    assert run["sent_rows"] == 1

    attempts = client.get(f"/api/v2/runs/{run_id}/attempts").json()
    assert any(a["status"] == "final_fail" and a["email"] == "fail@firm.com" for a in attempts)
    assert any(a["status"] == "success" and a["email"] == "pass@firm.com" for a in attempts)


def test_sender_auth_failure_pauses_run(test_client):
    client, api_module = test_client
    sender_id = _create_sender(client)

    headers = [
        "first_name",
        "email",
        "context_bundle",
        "draft_subject",
        "draft_body",
        "review_status",
        "review_summary",
        "sources",
    ]
    rows = [["Amy", "amy@firm.com", "ctx", "Hello", "Body", "pass", "ok", "https://example.com/1"]]
    csv_data = _csv_bytes(headers, rows)
    import_res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id), "run_name": "sender-fail"},
        files={"file": ("stage2.csv", csv_data, "text/csv")},
    )
    run_id = import_res.json()["run_id"]
    client.post(f"/api/v2/runs/{run_id}/confirm")

    class FakeAuthFailure:
        success = False
        error_type = "auth"
        error_message = "bad credentials"
        smtp_response = None

    api_module.worker_manager._send_fn = lambda **kwargs: FakeAuthFailure()
    client.post(f"/api/v2/runs/{run_id}/start")

    run = _wait_for_status(client, run_id, "paused")
    assert "Sender failure" in (run["stop_reason"] or "")


def test_export_csv_endpoint(test_client):
    client, api_module = test_client
    sender_id = _create_sender(client)

    headers = [
        "first_name",
        "email",
        "context_bundle",
        "draft_subject",
        "draft_body",
        "review_status",
        "review_summary",
        "sources",
    ]
    rows = [["Amy", "amy@firm.com", "ctx", "Hello", "Body", "pass", "ok", "https://example.com/1"]]
    csv_data = _csv_bytes(headers, rows)
    import_res = client.post(
        "/api/v2/runs/import-stage2",
        data={"sender_id": str(sender_id), "run_name": "export-run"},
        files={"file": ("stage2.csv", csv_data, "text/csv")},
    )
    run_id = import_res.json()["run_id"]
    client.post(f"/api/v2/runs/{run_id}/confirm")

    class FakeSendResult:
        success = True
        error_type = None
        error_message = None
        smtp_response = "ok"

    api_module.worker_manager._send_fn = lambda **kwargs: FakeSendResult()
    client.post(f"/api/v2/runs/{run_id}/start")
    _wait_for_status(client, run_id, "completed")

    export_res = client.get(f"/api/v2/exports/{run_id}")
    assert export_res.status_code == 200
    assert "text/csv" in export_res.headers["content-type"]
    assert "amy@firm.com" in export_res.text
