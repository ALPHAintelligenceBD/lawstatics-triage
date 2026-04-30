"""
app.py — FastAPI Backend (The Command Center)
==============================================

PURPOSE:
    This is the web server that powers the Outreach Wizard UI.
    It defines the API endpoints that the frontend (app.js) calls
    when you click Send, Skip, Save Edits, or Export.

WHY THIS IS A SEPARATE FILE:
    - It's the "traffic controller" that connects the UI, the database,
      and the email sender together.
    - It enforces business rules (like dedup) at the HTTP layer.

HOW TO RUN:
    uvicorn app:app --reload
    Then open http://localhost:8000 in your browser.
"""
import os
import csv
import io
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# Import our database functions and email sender
from db import (
    init_db, get_queue, get_firm,
    is_already_sent, mark_sent, mark_skipped,
    update_draft, get_stats, export_sent_log,
    get_send_enabled, set_send_enabled,
    log_safety_block, export_safety_block_log,
)
from email_sender import send_email

# ── Create the FastAPI application instance ───────────────────────────────
app = FastAPI(title="Outreach Wizard", version="1.0.0")


@app.on_event("startup")
def startup():
    """
    Runs once when the server boots up.
    Creates the database tables if they don't exist yet.
    """
    init_db()


# ══════════════════════════════════════════════════════════════════════════════
# DATA FETCH ENDPOINTS — Reading data for the UI
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/queue")
def queue():
    """
    Returns the list of firms waiting to be sent.

    The frontend calls this on page load and after processing all items in
    its local array. The results drive which firm is shown on screen.

    Important: This query already excludes any email that exists in sent_log,
    so even "accidentally re-drafted" firms won't appear here.
    """
    return get_queue()


@app.get("/api/stats")
def stats():
    """
    Returns live counters for the header bar:
    { total: 100, sent: 40, skipped: 5, queued: 55 }
    """
    return get_stats()


@app.get("/api/settings/send-enabled")
def get_send_enabled_setting():
    """Returns the current value of the global send safety switch."""
    return {"enabled": get_send_enabled()}


class SendToggleRequest(BaseModel):
    enabled: bool


@app.post("/api/settings/send-enabled")
def set_send_enabled_setting(req: SendToggleRequest):
    """Persists the global send safety switch."""
    return {"enabled": set_send_enabled(req.enabled)}


@app.get("/api/firm/{firm_id}")
def firm(firm_id: int):
    """Fetches one specific firm by database ID."""
    f = get_firm(firm_id)
    if not f:
        raise HTTPException(status_code=404, detail="Firm not found")
    return f


# ══════════════════════════════════════════════════════════════════════════════
# SEND ENDPOINT — The most critical operation
# ══════════════════════════════════════════════════════════════════════════════

class SendRequest(BaseModel):
    """
    What the frontend must send in the POST body.
    Pydantic validates that both fields are present.
    """
    subject: str
    body: str


@app.post("/api/send/{firm_id}")
def send(firm_id: int, req: SendRequest):
    """
    The full send pipeline:

    Step 1: Look up the firm in the database.
    Step 2: Check the sent_log to make sure we haven't already emailed them.
    Step 3: Call email_sender.send_email() to dispatch via SMTP.
    Step 4: If SMTP succeeded, permanently log it in sent_log.

    Error responses:
    - 404: firm_id doesn't exist
    - 409: duplicate — this email was already sent
    - 500: SMTP failed (bad password, network error, etc.)
    """
    # ── Step 1: Firm lookup ───────────────────────────────────────────────
    firm = get_firm(firm_id)
    if not firm:
        raise HTTPException(status_code=404, detail="Firm not found")

    subject = req.subject.strip()
    body = req.body.strip()

    if not get_send_enabled():
        log_safety_block(firm_id, firm["email"], "send_disabled")
        raise HTTPException(
            status_code=403,
            detail="Sending is disabled. Turn on Send Enabled to continue."
        )

    if len(subject) < 3:
        log_safety_block(firm_id, firm["email"], "subject_too_short")
        raise HTTPException(
            status_code=400,
            detail="Subject must be at least 3 characters."
        )

    if len(body) < 3:
        log_safety_block(firm_id, firm["email"], "body_too_short")
        raise HTTPException(
            status_code=400,
            detail="Body must be at least 3 characters."
        )

    # ── Step 2: Deduplication check ───────────────────────────────────────
    # This queries the immutable sent_log table. Even if email_status
    # was accidentally reset to 'drafted', this blocks the duplicate.
    if is_already_sent(firm["email"]):
        raise HTTPException(
            status_code=409,  # HTTP 409 = Conflict (standard for duplicates)
            detail=f"Already sent to {firm['email']} — skipping to prevent duplicate"
        )

    # ── Step 3: Actually send the email ───────────────────────────────────
    result = send_email(firm["email"], subject, body)

    # If SMTP failed, we do NOT mark anything as sent.
    # The firm stays in the queue and the UI shows the error.
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result.get("error", "Send failed — check SMTP config in .env")
        )

    # ── Step 4: Record the successful send ────────────────────────────────
    # This writes to both the firms table AND the sent_log table.
    mark_sent(firm_id, firm["email"], subject, body)

    return {"ok": True}


# ══════════════════════════════════════════════════════════════════════════════
# SKIP ENDPOINT — Mark a firm as skipped
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/skip/{firm_id}")
def skip(firm_id: int):
    """
    Marks a firm as 'skipped'. Removes it from the queue.
    The firm can be re-queued later using the skip-revisit prompt.
    """
    firm = get_firm(firm_id)
    if not firm:
        raise HTTPException(status_code=404, detail="Firm not found")

    mark_skipped(firm_id, firm["email"])
    return {"ok": True}


# ══════════════════════════════════════════════════════════════════════════════
# REGEN (SAVE EDITS) ENDPOINT — Update the draft inline
# ══════════════════════════════════════════════════════════════════════════════

class RegenRequest(BaseModel):
    subject: str
    body: str


@app.post("/api/regen/{firm_id}")
def regen(firm_id: int, req: RegenRequest):
    """
    Saves the user's inline edits to subject/body back to the database.
    Called when the user modifies the email text and clicks Save Edits (R).

    ─────────────────────────────────────────────────────────────────────
    LLM REGEN PLACEHOLDER
    ─────────────────────────────────────────────────────────────────────
    Currently this just saves what the user typed.
    To wire a live LLM regeneration:
    1. Create llm_engine.py with your provider (Gemini / OpenAI / Ollama)
    2. Call: subject, body = llm_engine.generate(get_firm(firm_id))
    3. Pass the LLM output to update_draft() instead of req.subject/body
    ─────────────────────────────────────────────────────────────────────
    """
    if not get_firm(firm_id):
        raise HTTPException(status_code=404, detail="Firm not found")

    update_draft(firm_id, req.subject, req.body)
    return {"ok": True, "subject": req.subject, "body": req.body}


# ══════════════════════════════════════════════════════════════════════════════
# EXPORT ENDPOINT — Download sent history as CSV
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/export")
def export_csv():
    """
    Streams the complete sent_log as a downloadable CSV file.
    Used for record-keeping and reporting after send sessions.
    """
    rows = export_sent_log()
    output = io.StringIO()

    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sent_log.csv"'},
    )


@app.get("/api/export/safety-blocks")
def export_safety_blocks_csv():
    """
    Streams all pre-send safety gate blocks as a downloadable CSV file.
    """
    rows = export_safety_block_log()
    output = io.StringIO()

    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="safety_block_log.csv"'},
    )


# ══════════════════════════════════════════════════════════════════════════════
# STATIC FILE SERVE — Frontend HTML/CSS/JS
# ══════════════════════════════════════════════════════════════════════════════
# This MUST be the last route definition in the file.
# It acts as a catch-all: any URL not matched by the API routes above
# will attempt to serve a file from the static/ directory.

_static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
if os.path.isdir(_static_dir):
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="static")
