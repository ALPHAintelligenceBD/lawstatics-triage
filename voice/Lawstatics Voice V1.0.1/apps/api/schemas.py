"""Shared enums and API-facing dataclasses stay together so edits are easy to make."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class ProviderName(StrEnum):
    OPENAI = "openai"
    GOOGLE = "google"


class RoleName(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    FIRM_ADMIN = "firm_admin"
    INTAKE_STAFF = "intake_staff"


class UrgencyLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CallStatus(StrEnum):
    NEW = "new"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


class EventType(StrEnum):
    CALL_STARTED = "call.started"
    CALL_ANSWERED = "call.answered"
    CALL_ENDED = "call.ended"
    MEDIA_CONNECTED = "media.connected"
    MEDIA_DISCONNECTED = "media.disconnected"
    CALLER_SPEECH_STARTED = "caller.speech.started"
    CALLER_SPEECH_STOPPED = "caller.speech.stopped"
    ASSISTANT_SPEECH_STARTED = "assistant.speech.started"
    ASSISTANT_SPEECH_STOPPED = "assistant.speech.stopped"
    ASSISTANT_INTERRUPTED = "assistant.interrupted"
    TRANSCRIPT_PARTIAL = "transcript.partial"
    TRANSCRIPT_FINAL = "transcript.final"
    STATE_UPDATED = "state.updated"
    RULE_EVALUATED = "rule.evaluated"
    ESCALATION_TRIGGERED = "escalation.triggered"
    PACKET_GENERATION_STARTED = "packet.generation.started"
    PACKET_GENERATED = "packet.generated"
    DOCUMENT_REQUESTED = "document.requested"
    DOCUMENT_UPLOADED = "document.uploaded"
    SMS_SENT = "sms.sent"
    PROVIDER_ERROR = "provider.error"
    SYSTEM_ERROR = "system.error"
    NOTIFICATION_SENT = "notification.sent"
    VAPI_CALL_STARTED = "vapi.call.started"
    VAPI_CALL_ENDED = "vapi.call.ended"


@dataclass(slots=True)
class QuestionPolicy:
    label: str
    importance: int = 2
    enabled: bool = True


@dataclass(slots=True)
class TenantConfig:
    tenant_id: str
    display_name: str
    provider_preference: ProviderName = ProviderName.OPENAI
    intro_disclosure: str = (
        "Hello, this is the automated intake assistant for the law firm. "
        "I can help collect information and arrange a callback."
    )
    recording_disclosure: str = (
        "This call may be recorded and reviewed to help the firm evaluate your case."
    )
    question_policy: dict[str, Any] = field(default_factory=dict)
    escalation_keywords: list[str] = field(
        default_factory=lambda: ["attorney", "lawyer now", "death", "severe", "emergency"]
    )
    severe_injury_keywords: list[str] = field(
        default_factory=lambda: ["brain", "spinal", "paralyzed", "icu", "surgery", "fracture"]
    )
    follow_up_sms_template: str = (
        "Thank you for speaking with the firm. Upload documents here: {upload_link}"
    )


@dataclass(slots=True)
class LoginRequest:
    email: str
    password: str


@dataclass(slots=True)
class ConfigUpdateRequest:
    payload: dict[str, Any]


@dataclass(slots=True)
class UploadSessionRequest:
    call_id: str
    filename: str
    channel: str = "sms"


@dataclass(slots=True)
class UploadCompleteRequest:
    token: str
    filename: str
    size_bytes: int


@dataclass(slots=True)
class RealtimeMessage:
    type: str
    text: str = ""
    is_final: bool = True
    payload: dict[str, Any] = field(default_factory=dict)


def dataclass_to_dict(instance: Any) -> dict[str, Any]:
    return asdict(instance)
