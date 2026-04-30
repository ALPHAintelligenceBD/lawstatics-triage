"""FastAPI application for Outreach Wizard V2."""

from __future__ import annotations

import csv
import io
import json
import os
import re
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from owv2.config import (
    DEFAULT_CADENCE_MAX_SEC,
    DEFAULT_CADENCE_MIN_SEC,
    DEFAULT_DAILY_CAP,
)
from owv2 import db
from owv2.orchestrator import worker_manager
from owv2.security import decrypt_secret, encrypt_secret
from owv2.smtp_client import test_smtp_connection


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REQUIRED_STAGE2_COLUMNS = {
    "first_name",
    "email",
    "context_bundle",
    "draft_subject",
    "draft_body",
    "review_status",
    "review_summary",
    "sources",
}

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Outreach Wizard V2", version="2.0.0", lifespan=lifespan)


class SenderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    from_name: str = Field(min_length=1, max_length=120)
    from_email: str = Field(min_length=3, max_length=255)
    smtp_host: str = Field(min_length=1, max_length=255)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = Field(min_length=1, max_length=255)
    smtp_password: str = Field(min_length=1, max_length=1024)
    use_tls: bool = True
    is_active: bool = True


def _parse_sources(raw: str) -> list[str]:
    value = (raw or "").strip()
    if not value:
        return []
    if value.startswith("["):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(v).strip() for v in parsed if str(v).strip()]
        except json.JSONDecodeError:
            pass
    splitters = [",", "\n", ";"]
    parts = [value]
    for sep in splitters:
        if sep in value:
            parts = [p for part in parts for p in part.split(sep)]
    return [p.strip() for p in parts if p.strip()]


def _build_lead_status(row: dict[str, str]) -> tuple[str, str | None]:
    email = (row.get("email") or "").strip().lower()
    review_status = (row.get("review_status") or "").strip().lower()
    draft_subject = (row.get("draft_subject") or "").strip()
    draft_body = (row.get("draft_body") or "").strip()

    if not EMAIL_RE.match(email):
        return "blocked_schema", "Invalid email format."
    if review_status not in {"pass", "fail"}:
        return "blocked_schema", "review_status must be pass or fail."
    if review_status == "pass" and len(draft_subject) < 3:
        return "blocked_schema", "draft_subject too short for pass row."
    if review_status == "pass" and len(draft_body) < 3:
        return "blocked_schema", "draft_body too short for pass row."
    if review_status == "fail":
        return "blocked_review_fail", "Verifier marked lead as fail."
    return "queued", None


def _validate_stage2_csv(reader: csv.DictReader) -> tuple[list[dict[str, Any]], dict[str, int]]:
    rows: list[dict[str, Any]] = []
    total_rows = 0
    valid_rows = 0
    pass_rows = 0
    fail_rows = 0
    blocked_rows = 0
    queued_rows = 0

    for idx, raw in enumerate(reader, start=2):
        total_rows += 1
        normalized = {k: (v or "") for k, v in raw.items()}
        status, error_text = _build_lead_status(normalized)

        review_status = normalized.get("review_status", "").strip().lower()
        if review_status in {"pass", "fail"}:
            valid_rows += 1
            if review_status == "pass":
                pass_rows += 1
            if review_status == "fail":
                fail_rows += 1

        if status == "queued":
            queued_rows += 1
        else:
            blocked_rows += 1
            if error_text:
                error_text = f"Row {idx}: {error_text}"

        rows.append(
            {
                "first_name": normalized.get("first_name", "").strip(),
                "email": normalized.get("email", "").strip().lower(),
                "context_bundle": normalized.get("context_bundle", "").strip(),
                "draft_subject": normalized.get("draft_subject", "").strip(),
                "draft_body": normalized.get("draft_body", "").strip(),
                "review_status": review_status,
                "review_summary": normalized.get("review_summary", "").strip(),
                "sources_raw": normalized.get("sources", "").strip(),
                "status": status,
                "error_text": error_text,
            }
        )

    return rows, {
        "total_rows": total_rows,
        "valid_rows": valid_rows,
        "pass_rows": pass_rows,
        "fail_rows": fail_rows,
        "blocked_rows": blocked_rows,
        "queued_rows": queued_rows,
    }


@app.get("/api/v2/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/api/v2/senders")
def create_sender(req: SenderCreateRequest) -> dict[str, Any]:
    if not EMAIL_RE.match(req.from_email.strip().lower()):
        raise HTTPException(status_code=400, detail="from_email is invalid.")

    token = encrypt_secret(req.smtp_password)
    sender = db.create_sender(
        name=req.name,
        from_name=req.from_name,
        from_email=req.from_email.strip().lower(),
        smtp_host=req.smtp_host,
        smtp_port=req.smtp_port,
        smtp_user=req.smtp_user,
        secret_token=token,
        use_tls=req.use_tls,
        is_active=req.is_active,
    )
    return sender


@app.get("/api/v2/senders")
def list_senders() -> list[dict[str, Any]]:
    return db.list_senders()


@app.post("/api/v2/senders/{sender_id}/test-smtp")
def test_sender_smtp(sender_id: int) -> dict[str, Any]:
    sender = db.get_sender(sender_id)
    if not sender:
        raise HTTPException(status_code=404, detail="Sender not found.")

    try:
        smtp_password = decrypt_secret(sender["secret_token"])
    except Exception as exc:
        return {"ok": False, "error_type": "auth", "message": f"Secret decrypt failed: {exc}"}

    result = test_smtp_connection(
        smtp_host=sender["smtp_host"],
        smtp_port=int(sender["smtp_port"]),
        smtp_user=sender["smtp_user"],
        smtp_password=smtp_password,
        use_tls=bool(sender["use_tls"]),
    )
    return {
        "ok": result.success,
        "error_type": result.error_type,
        "message": result.error_message,
        "smtp_response": result.smtp_response,
    }


@app.get("/api/v2/runs")
def list_runs() -> list[dict[str, Any]]:
    return db.list_runs()


@app.post("/api/v2/runs/import-stage2")
async def import_stage2_csv(
    sender_id: int = Form(...),
    run_name: str | None = Form(None),
    cadence_min_sec: int = Form(DEFAULT_CADENCE_MIN_SEC),
    cadence_max_sec: int = Form(DEFAULT_CADENCE_MAX_SEC),
    daily_cap: int = Form(DEFAULT_DAILY_CAP),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    sender = db.get_sender(sender_id)
    if not sender:
        raise HTTPException(status_code=404, detail="Sender not found.")

    if cadence_min_sec < 1 or cadence_max_sec < 1:
        raise HTTPException(status_code=400, detail="Cadence values must be >= 1 second.")
    if cadence_max_sec < cadence_min_sec:
        cadence_min_sec, cadence_max_sec = cadence_max_sec, cadence_min_sec
    if daily_cap < 1:
        raise HTTPException(status_code=400, detail="daily_cap must be >= 1.")

    try:
        raw_bytes = await file.read()
        decoded = raw_bytes.decode("utf-8-sig")
    except Exception:
        raise HTTPException(status_code=400, detail="Could not decode CSV file as UTF-8.")

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV must include a header row.")

    incoming_headers = {h.strip() for h in reader.fieldnames if h and h.strip()}
    missing = sorted(REQUIRED_STAGE2_COLUMNS - incoming_headers)
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {', '.join(missing)}")

    parsed_rows, metrics = _validate_stage2_csv(reader)
    if metrics["total_rows"] == 0:
        raise HTTPException(status_code=400, detail="CSV has no data rows.")

    run_id = db.create_campaign_run(
        run_name=run_name,
        sender_id=sender_id,
        cadence_min_sec=cadence_min_sec,
        cadence_max_sec=cadence_max_sec,
        daily_cap=daily_cap,
        total_rows=metrics["total_rows"],
        valid_rows=metrics["valid_rows"],
        pass_rows=metrics["pass_rows"],
        fail_rows=metrics["fail_rows"],
        blocked_rows=metrics["blocked_rows"],
        queued_rows=metrics["queued_rows"],
    )

    for row in parsed_rows:
        lead_id = db.insert_lead(
            run_id=run_id,
            first_name=row["first_name"],
            email=row["email"],
            context_bundle=row["context_bundle"],
            draft_subject=row["draft_subject"],
            draft_body=row["draft_body"],
            sources=row["sources_raw"],
            review_status=row["review_status"],
            review_summary=row["review_summary"],
            status=row["status"],
            error_text=row["error_text"],
        )
        db.insert_source_evidence(lead_id, _parse_sources(row["sources_raw"]))

    counters = db.refresh_run_counters(run_id)
    db.add_audit_event(run_id, "run_imported_stage2", {**metrics, **counters, "filename": file.filename})
    run = db.get_run(run_id)
    return {
        "run_id": run_id,
        "run": run,
        "metrics": metrics,
        "counters": counters,
    }


@app.get("/api/v2/runs/{run_id}/validation")
def run_validation(run_id: int) -> dict[str, Any]:
    report = db.get_validation_report(run_id)
    if not report:
        raise HTTPException(status_code=404, detail="Run not found.")
    return report


@app.post("/api/v2/runs/{run_id}/confirm")
def confirm_run(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    db.refresh_run_counters(run_id)
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    if int(run["queued_rows"]) < 1:
        raise HTTPException(status_code=400, detail="No sendable rows. review_status=pass rows are required.")
    if run["status"] in {"running", "completed", "stopped", "failed"}:
        raise HTTPException(status_code=400, detail=f"Run is in {run['status']} status and cannot be confirmed.")

    db.set_run_confirmed(run_id, True, "ready")
    db.add_audit_event(run_id, "run_confirmed")
    return db.get_run(run_id) or {}


@app.post("/api/v2/runs/{run_id}/start")
def start_run(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    if not int(run["confirmed"]):
        raise HTTPException(status_code=400, detail="Run is not confirmed.")
    if run["status"] in {"completed", "stopped", "failed"}:
        raise HTTPException(status_code=400, detail=f"Run in terminal status: {run['status']}.")

    db.set_run_status(run_id, "running", None)
    db.add_audit_event(run_id, "run_started")
    worker_manager.start(run_id)
    run = db.get_run(run_id)
    return {"ok": True, "run": run, "worker_running": worker_manager.is_running(run_id)}


@app.post("/api/v2/runs/{run_id}/pause")
def pause_run(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    if run["status"] not in {"running", "paused"}:
        raise HTTPException(status_code=400, detail=f"Run in {run['status']} status.")
    db.set_run_status(run_id, "paused", "Paused by operator.")
    db.add_audit_event(run_id, "run_paused_manual")
    return {"ok": True, "run": db.get_run(run_id)}


@app.post("/api/v2/runs/{run_id}/resume")
def resume_run(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    if run["status"] not in {"paused", "ready"}:
        raise HTTPException(status_code=400, detail=f"Run in {run['status']} status.")
    if not int(run["confirmed"]):
        raise HTTPException(status_code=400, detail="Run is not confirmed.")

    db.set_run_status(run_id, "running", None)
    db.add_audit_event(run_id, "run_resumed_manual")
    worker_manager.start(run_id)
    return {"ok": True, "run": db.get_run(run_id), "worker_running": worker_manager.is_running(run_id)}


@app.post("/api/v2/runs/{run_id}/stop")
def stop_run(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    worker_manager.stop(run_id)
    db.set_run_status(run_id, "stopped", "Stopped by operator.")
    db.add_audit_event(run_id, "run_stopped_manual")
    return {"ok": True, "run": db.get_run(run_id)}


@app.get("/api/v2/runs/{run_id}/status")
def run_status(run_id: int) -> dict[str, Any]:
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    counters = db.refresh_run_counters(run_id)
    run = db.get_run(run_id)
    return {
        "run": run,
        "counters": counters,
        "worker_running": worker_manager.is_running(run_id),
    }


@app.get("/api/v2/runs/{run_id}/attempts")
def run_attempts(run_id: int) -> list[dict[str, Any]]:
    if not db.get_run(run_id):
        raise HTTPException(status_code=404, detail="Run not found.")
    return db.get_run_attempts(run_id)


@app.get("/api/v2/exports/{run_id}")
def export_run(run_id: int) -> StreamingResponse:
    if not db.get_run(run_id):
        raise HTTPException(status_code=404, detail="Run not found.")

    rows = db.get_export_rows(run_id)
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="run_{run_id}_export.csv"'},
    )


_static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static")
_static_dir = os.path.abspath(_static_dir)
if os.path.isdir(_static_dir):
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="static")
