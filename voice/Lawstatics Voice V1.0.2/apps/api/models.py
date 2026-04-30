"""Persisted entities are plain dataclasses so the business logic is easy to follow."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .schemas import CallStatus, RoleName, TenantConfig, UrgencyLevel, new_id, utc_now


@dataclass(slots=True)
class TenantPhoneNumber:
    number: str
    label: str = "primary"


@dataclass(slots=True)
class Tenant:
    id: str
    name: str
    phone_numbers: list[TenantPhoneNumber]
    config: TenantConfig
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class User:
    id: str
    tenant_id: str
    email: str
    password: str
    role: RoleName
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class IntakeState:
    caller_name: str = ""
    caller_phone: str = ""
    best_callback_number: str = ""
    relationship_to_injured_person: str = ""
    incident_type: str = ""
    incident_date_time: str = ""
    incident_location: str = ""
    incident_summary: str = ""
    injury_status: str = ""
    injury_summary: str = ""
    treatment_status: str = ""
    treatment_summary: str = ""
    police_report_status: str = ""
    opposing_party_context: str = ""
    vehicle_context: str = ""
    employer_context: str = ""
    represented_by_counsel: str = ""
    urgency_level: str = UrgencyLevel.LOW.value
    escalation_recommendation: str = "review_later"
    completeness_score: int = 0
    confidence_score: int = 0
    contradiction_flags: list[str] = field(default_factory=list)
    callback_requested: bool = False
    callback_preference: str = ""
    document_request_status: str = "not_requested"
    next_action: str = "continue_intake"
    transcript_ref: str = ""
    recording_ref: str = ""
    latest_summary: str = ""

    def apply_patch(self, patch: dict[str, Any]) -> None:
        for key, value in patch.items():
            if hasattr(self, key):
                setattr(self, key, value)


@dataclass(slots=True)
class CallEventRecord:
    id: str
    call_id: str
    event_type: str
    source: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class TranscriptSegmentRecord:
    id: str
    call_id: str
    speaker: str
    text: str
    is_final: bool
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class DecisionPacket:
    id: str
    call_id: str
    summary: str
    fact_table: dict[str, Any]
    risk_flags: list[str]
    completeness_note: str
    recommended_next_step: str
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class DocumentRequest:
    id: str
    call_id: str
    token: str
    channel: str
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class UploadedDocument:
    id: str
    call_id: str
    filename: str
    size_bytes: int
    storage_key: str
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class NotificationRecord:
    id: str
    call_id: str
    tier: str          # "high" | "medium" | "low"
    channel: str       # "log" | "sms" | "email"
    recipient: str     # lawyer email or phone
    message: str
    sent_at: str = field(default_factory=utc_now)



@dataclass(slots=True)
class CallSession:
    id: str
    tenant_id: str
    external_call_sid: str
    caller_phone: str
    called_number: str
    status: CallStatus = CallStatus.NEW
    state: IntakeState = field(default_factory=IntakeState)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


def seed_question_policy() -> dict[str, Any]:
    return {
        "incident_type": {"label": "What kind of incident happened?", "importance": 3, "enabled": True},
        "incident_date_time": {"label": "When did it happen?", "importance": 3, "enabled": True},
        "incident_location": {"label": "Where did it happen?", "importance": 2, "enabled": True},
        "injury_status": {"label": "Were there injuries?", "importance": 3, "enabled": True},
        "treatment_status": {"label": "Have you received treatment?", "importance": 2, "enabled": True},
        "represented_by_counsel": {"label": "Are you already represented?", "importance": 3, "enabled": True},
    }


def build_seed_tenant(phone_number: str) -> Tenant:
    config = TenantConfig(
        tenant_id="tenant_demo",
        display_name="Demo Injury Law",
        question_policy=seed_question_policy(),
    )
    return Tenant(
        id="tenant_demo",
        name="Demo Injury Law",
        phone_numbers=[TenantPhoneNumber(number=phone_number)],
        config=config,
    )


def build_seed_user(tenant_id: str, email: str, password: str) -> User:
    return User(
        id=new_id("user"),
        tenant_id=tenant_id,
        email=email,
        password=password,
        role=RoleName.PLATFORM_ADMIN,
    )
