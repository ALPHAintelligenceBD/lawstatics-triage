"""Packet generation is centralized here so review output remains consistent across the system."""

from __future__ import annotations

from .models import CallSession, DecisionPacket
from .schemas import new_id


def build_packet(call: CallSession) -> DecisionPacket:
    state = call.state
    summary = (
        f"{state.caller_name or 'Caller'} reported a {state.incident_type or 'personal injury incident'} "
        f"at {state.incident_location or 'an unspecified location'} around {state.incident_date_time or 'an unspecified time'}. "
        f"Injury status: {state.injury_status or 'unknown'}. "
        f"Treatment status: {state.treatment_status or 'unknown'}. "
        f"Urgency: {state.urgency_level}. Recommendation: {state.escalation_recommendation}."
    )

    risk_flags = []
    if state.urgency_level == "high":
        risk_flags.append("high_urgency")
    if state.represented_by_counsel == "yes":
        risk_flags.append("already_represented")
    if state.confidence_score < 60:
        risk_flags.append("low_confidence")

    completeness_note = f"Completeness {state.completeness_score}%, confidence {state.confidence_score}%."

    return DecisionPacket(
        id=new_id("pkt"),
        call_id=call.id,
        summary=summary,
        fact_table={
            "caller_name": state.caller_name,
            "callback_number": state.best_callback_number,
            "incident_type": state.incident_type,
            "incident_date_time": state.incident_date_time,
            "incident_location": state.incident_location,
            "injury_status": state.injury_status,
            "treatment_status": state.treatment_status,
            "represented_by_counsel": state.represented_by_counsel,
            "callback_requested": state.callback_requested,
        },
        risk_flags=risk_flags,
        completeness_note=completeness_note,
        recommended_next_step=state.next_action,
    )
