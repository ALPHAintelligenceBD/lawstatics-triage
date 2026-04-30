"""Notification dispatch based on call urgency scoring — vendor-agnostic, no Vapi knowledge."""

from __future__ import annotations

import logging
from typing import Protocol

from .config import settings
from .db import get_repository
from .models import NotificationRecord
from .schemas import new_id

logger = logging.getLogger(__name__)


# ── Pluggable channel protocol — swap LogChannel for SMSChannel / EmailChannel later ──


class NotificationChannel(Protocol):
    def send(self, recipient: str, message: str) -> bool:
        ...


class LogChannel:
    """V1 default — logs to stdout. Replace with SMS/email when ready."""

    def send(self, recipient: str, message: str) -> bool:
        logger.info("📩 NOTIFICATION → %s: %s", recipient, message)
        return True


def _get_channel() -> NotificationChannel:
    # Future: pick channel based on config (sms / email / log)
    return LogChannel()


def dispatch_notifications(call_id: str) -> list[NotificationRecord]:
    """Dispatch lawyer notifications based on the call's urgency tier.

    HIGH:   2 notifications (immediate + follow-up reminder)
    MEDIUM: 1 notification
    LOW:    queued silently — no active notification
    """
    repo = get_repository()
    call = repo.get_call(call_id)
    if not call:
        return []

    packet = repo.packets.get(call_id)
    urgency = call.state.urgency_level
    channel = _get_channel()
    records: list[NotificationRecord] = []

    # Default recipient — in production this comes from the tenant's lawyer roster
    recipient = settings.demo_admin_email

    if urgency == "high":
        # First alert — immediate
        msg1 = (
            f"🔴 URGENT INTAKE — {call.state.caller_name or 'Unknown caller'}: "
            f"{call.state.incident_type or 'incident'} at {call.state.incident_location or 'unknown location'}. "
            f"Confidence: {call.state.confidence_score}%. "
            f"Action: {call.state.escalation_recommendation}."
        )
        channel.send(recipient, msg1)
        records.append(_store(repo, call_id, "high", recipient, msg1))

        # Second alert — reminder
        msg2 = (
            f"⏰ REMINDER: Urgent intake from {call.state.caller_name or 'Unknown'} "
            f"still needs callback. Call ID: {call_id}."
        )
        channel.send(recipient, msg2)
        records.append(_store(repo, call_id, "high", recipient, msg2))

    elif urgency == "medium":
        msg = (
            f"🟡 New intake — {call.state.caller_name or 'Unknown caller'}: "
            f"{call.state.incident_type or 'incident'}. "
            f"Confidence: {call.state.confidence_score}%. "
            f"Review recommended."
        )
        channel.send(recipient, msg)
        records.append(_store(repo, call_id, "medium", recipient, msg))

    else:
        # LOW — queue silently, just log it
        logger.info(
            "📋 Queued low-urgency intake for %s (call %s) — no active notification.",
            call.state.caller_name or "Unknown", call_id,
        )

    return records


def _store(repo, call_id: str, tier: str, recipient: str, message: str) -> NotificationRecord:
    record = NotificationRecord(
        id=new_id("ntf"),
        call_id=call_id,
        tier=tier,
        channel="log",  # V1 default
        recipient=recipient,
        message=message,
    )
    repo.store_notification(call_id, record)
    return record
