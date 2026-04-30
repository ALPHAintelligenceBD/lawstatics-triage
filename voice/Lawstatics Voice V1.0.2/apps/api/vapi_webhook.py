"""Vapi webhook adapter — the ONLY file that knows about Vapi payload shapes.

Receives Vapi Server URL events, maps them to domain calls, and routes
to the vendor-agnostic intake/rules/packets pipeline.

To swap Vapi out later: replace this file and mount the new router in main.py.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import asdict

from fastapi import APIRouter, Request

from .config import settings
from .db import get_repository
from .intake import merge_transcript_into_call
from .jobs import runner
from .notifications import dispatch_notifications
from .rules import evaluate_state
from .schemas import CallStatus, EventType
from .tracer import PipelineTrace

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/vapi", tags=["vapi"])


# ── Helpers ──────────────────────────────────────────────────────────────────


def _extract_call_id(message: dict) -> str | None:
    """Pull Vapi's call.id from the webhook payload."""
    call_obj = message.get("call", {})
    return call_obj.get("id")


def _extract_caller_phone(message: dict) -> str:
    """Pull the caller's phone number from the Vapi payload."""
    call_obj = message.get("call", {})
    customer = call_obj.get("customer", {})
    return customer.get("number", "")


def _extract_called_number(message: dict) -> str:
    """Pull the dialled number from the Vapi payload."""
    call_obj = message.get("call", {})
    phone_number = call_obj.get("phoneNumber", {})
    return phone_number.get("number", settings.twilio_voice_number)


# ── Main webhook endpoint ────────────────────────────────────────────────────


@router.post("/events")
async def vapi_events(request: Request) -> dict:
    """Single Server URL endpoint — receives all Vapi webhook events.

    Configure this URL in the Vapi dashboard:
    https://<your-server>/v1/vapi/events
    """
    # ── Parse incoming event ──
    with PipelineTrace() as trace:

        with trace.span("json_parse", body_size=request.headers.get("content-length", "?")):
            body = await request.json()

        message = body.get("message", {})
        msg_type = message.get("type", "")
        vapi_call_id = _extract_call_id(message) or ""

        trace.call_id = vapi_call_id
        trace.event_type = msg_type

        logger.info("Vapi event received: %s", msg_type)

        if msg_type == "status-update":
            result = _handle_status_update(message, trace)

        elif msg_type == "transcript":
            result = _handle_transcript(message, trace)

        elif msg_type == "end-of-call-report":
            result = _handle_end_of_call(message, trace)

        elif msg_type == "tool-calls":
            result = _handle_tool_calls(message, trace)

        elif msg_type == "assistant-request":
            result = _handle_assistant_request(message, trace)

        else:
            logger.debug("Unhandled Vapi event type: %s", msg_type)
            result = {"ok": True}

    # trace.print_report() is called automatically via __exit__
    return result


# ── Event handlers ───────────────────────────────────────────────────────────


def _handle_status_update(message: dict, trace: PipelineTrace) -> dict:
    """Called when the call status changes (ringing, in-progress, ended)."""
    status = message.get("status", "")
    vapi_call_id = _extract_call_id(message)

    if status == "in-progress" and vapi_call_id:
        with trace.span("db_lookup", op="find_or_create"):
            repo = get_repository()
            existing = repo.find_call_by_external_sid(vapi_call_id)

        if existing:
            return {"ok": True, "call_id": existing.id}

        with trace.span("call_create"):
            tenant = next(iter(repo.tenants.values()))
            caller_phone = _extract_caller_phone(message)
            called_number = _extract_called_number(message)

            call = repo.create_call(
                tenant_id=tenant.id,
                caller_phone=caller_phone,
                called_number=called_number,
                external_call_sid=vapi_call_id,
            )
            repo.add_event(call.id, EventType.VAPI_CALL_STARTED, "vapi", {
                "vapi_call_id": vapi_call_id, "caller_phone": caller_phone,
            })

        logger.info("Call started: %s (Vapi: %s)", call.id, vapi_call_id)
        return {"ok": True, "call_id": call.id}

    return {"ok": True}


def _handle_transcript(message: dict, trace: PipelineTrace) -> dict:
    """Called on each transcript event — run intake + rules on caller turns."""
    role = message.get("role", "")
    transcript_type = message.get("transcriptType", "")
    transcript_text = message.get("transcript", "").strip()
    vapi_call_id = _extract_call_id(message)

    if not transcript_text or not vapi_call_id:
        return {"ok": True}

    with trace.span("db_lookup", op="find_call"):
        repo = get_repository()
        call = repo.find_call_by_external_sid(vapi_call_id)

    if not call:
        logger.warning("Transcript for unknown call: %s", vapi_call_id)
        return {"ok": True}

    is_final = transcript_type == "final"

    with trace.span("transcript_store", role=role, is_final=is_final, text_len=len(transcript_text)):
        repo.add_transcript_segment(call.id, role, transcript_text, is_final)

    # Only run intake extraction + rules on final caller speech
    if role == "user" and is_final:
        with trace.span("intake_extraction", text_len=len(transcript_text)):
            patch = merge_transcript_into_call(call, transcript_text)
            fields_extracted = len(patch) if isinstance(patch, dict) else 0

        with trace.span("rules_evaluation"):
            config = repo.get_tenant_config(call.tenant_id)
            state_patch = evaluate_state(call.state, config)

        with trace.span("state_update", patch_size=len(state_patch)):
            repo.update_call_state(call.id, state_patch)

        # ── Placeholder: future context retrieval ──
        # with trace.span("context_retrieval", db="lawDB"):
        #     results = lawdb.query(query_text)

        # ── Placeholder: future prompt injection ──
        # with trace.span("prompt_injection"):
        #     dynamic_prompt = build_prompt(call.state, results)

        with trace.span("event_store"):
            repo.add_event(call.id, EventType.RULE_EVALUATED, "rules", {
                "completeness": call.state.completeness_score,
                "confidence": call.state.confidence_score,
                "urgency": call.state.urgency_level,
            })

            if call.state.urgency_level == "high":
                repo.add_event(call.id, EventType.ESCALATION_TRIGGERED, "rules", {
                    "recommendation": call.state.escalation_recommendation,
                })

        logger.info(
            "State updated for %s — completeness: %d%%, confidence: %d%%, urgency: %s",
            call.id, call.state.completeness_score, call.state.confidence_score,
            call.state.urgency_level,
        )

    return {"ok": True}


def _handle_end_of_call(message: dict, trace: PipelineTrace) -> dict:
    """Called when the call ends — generate packet + dispatch notifications."""
    vapi_call_id = _extract_call_id(message)
    if not vapi_call_id:
        return {"ok": True}

    with trace.span("db_lookup", op="find_call"):
        repo = get_repository()
        call = repo.find_call_by_external_sid(vapi_call_id)

    if not call:
        logger.warning("End-of-call for unknown call: %s", vapi_call_id)
        return {"ok": True}

    with trace.span("artifact_transcript_store"):
        artifact = message.get("artifact", {})
        messages = artifact.get("messages", [])
        stored = 0
        for msg in messages:
            role = msg.get("role", "")
            text = msg.get("message", "").strip()
            if text and role in ("user", "assistant"):
                speaker = "caller" if role == "user" else "assistant"
                repo.add_transcript_segment(call.id, speaker, text, True)
                stored += 1

    with trace.span("call_complete", segments_stored=stored):
        repo.update_call_status(call.id, CallStatus.COMPLETED)
        repo.add_event(call.id, EventType.VAPI_CALL_ENDED, "vapi", {
            "ended_reason": message.get("endedReason", "unknown"),
        })

    with trace.span("packet_generation"):
        runner.finalize_call(call.id, trace=trace)

    with trace.span("notification_dispatch"):
        notifications = dispatch_notifications(call.id)

    logger.info(
        "Call %s finalized — packet generated, %d notification(s) sent.",
        call.id, len(notifications),
    )

    return {"ok": True}


def _handle_tool_calls(message: dict, trace: PipelineTrace) -> dict:
    """Handle Vapi tool/function calls — future agentic features go here.

    V1: acknowledge all tool calls with empty results.
    Future: schedule callbacks, trigger doc upload SMS, etc.
    """
    with trace.span("tool_call_ack"):
        tool_call_list = message.get("toolCallList", [])
        results = []
        for tc in tool_call_list:
            results.append({
                "name": tc.get("name", ""),
                "toolCallId": tc.get("id", ""),
                "result": '{"status": "acknowledged"}',
            })
    return {"results": results}


def _handle_assistant_request(message: dict, trace: PipelineTrace) -> dict:
    """Handle dynamic assistant configuration requests.

    For V1: return nothing extra — the static prompt configured in the Vapi
    dashboard is sufficient. In future versions, this can inject live
    IntakeState context into the system prompt per-turn.
    """
    vapi_call_id = _extract_call_id(message)
    if not vapi_call_id:
        return {}

    with trace.span("db_lookup", op="find_call"):
        repo = get_repository()
        call = repo.find_call_by_external_sid(vapi_call_id)

    # For now, let Vapi use its dashboard-configured assistant.
    # Future: return a custom assistant config with state-injected prompt.
    if call:
        logger.debug("Assistant request for call %s — using dashboard config.", call.id)

    return {}
