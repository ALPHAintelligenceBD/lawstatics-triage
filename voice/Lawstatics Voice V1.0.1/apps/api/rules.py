"""Deterministic routing rules live outside the model so they stay observable and editable."""

from __future__ import annotations

from .models import IntakeState
from .schemas import TenantConfig, UrgencyLevel


REQUIRED_FIELDS = [
    "incident_type",
    "incident_date_time",
    "incident_location",
    "injury_status",
    "represented_by_counsel",
]


def calculate_completeness(state: IntakeState) -> int:
    present = sum(1 for field_name in REQUIRED_FIELDS if getattr(state, field_name))
    return int((present / len(REQUIRED_FIELDS)) * 100)


def calculate_confidence(state: IntakeState) -> int:
    score = 50
    if state.caller_name:
        score += 10
    if state.best_callback_number:
        score += 10
    if state.incident_summary:
        score += 10
    if state.injury_status:
        score += 10
    if state.contradiction_flags:
        score -= 20
    return max(0, min(score, 100))


def determine_urgency(state: IntakeState, config: TenantConfig) -> tuple[str, str, list[str]]:
    flags: list[str] = []
    combined = " ".join(
        [
            state.incident_summary.lower(),
            state.injury_summary.lower(),
            state.treatment_summary.lower(),
        ]
    )

    for keyword in config.escalation_keywords:
        if keyword in combined:
            flags.append(f"keyword:{keyword}")

    for keyword in config.severe_injury_keywords:
        if keyword in combined:
            flags.append(f"severe_injury:{keyword}")

    if state.callback_requested:
        flags.append("callback_requested")

    if state.represented_by_counsel == "yes":
        flags.append("already_represented")

    if any(item.startswith("severe_injury:") for item in flags):
        return UrgencyLevel.HIGH.value, "urgent_callback", flags
    if any(item.startswith("keyword:") for item in flags):
        return UrgencyLevel.HIGH.value, "urgent_callback", flags
    if state.injury_status == "reported":
        return UrgencyLevel.MEDIUM.value, "priority_review", flags
    return UrgencyLevel.LOW.value, "review_later", flags


def evaluate_state(state: IntakeState, config: TenantConfig) -> dict[str, object]:
    urgency, recommendation, flags = determine_urgency(state, config)
    completeness = calculate_completeness(state)
    confidence = calculate_confidence(state)

    if recommendation == "urgent_callback":
        next_action = "flag_for_immediate_callback"
    elif completeness < 60:
        next_action = "continue_intake"
    else:
        next_action = "prepare_packet_for_review"

    patch = {
        "urgency_level": urgency,
        "escalation_recommendation": recommendation,
        "completeness_score": completeness,
        "confidence_score": confidence,
        "next_action": next_action,
    }
    if flags:
        patch["latest_summary"] = f"Routing flags: {', '.join(flags)}"
    return patch
