"""State extraction lives in one module so the reduction logic stays easy to read and edit."""

from __future__ import annotations

import re
from dataclasses import asdict

from .models import CallSession, IntakeState
from .utils import compact_whitespace, normalize_phone


def _capture_after(pattern: str, text: str) -> str:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return compact_whitespace(match.group(1)) if match else ""


def extract_state_patch(text: str, state: IntakeState) -> dict[str, object]:
    lowered = text.lower()
    patch: dict[str, object] = {}

    if not state.caller_name:
        caller_name = _capture_after(r"(?:my name is|this is)\s+([a-zA-Z][a-zA-Z\s'-]{1,50})", text)
        if caller_name:
            patch["caller_name"] = caller_name

    if not state.incident_type:
        if "car accident" in lowered or "rear ended" in lowered or "crash" in lowered:
            patch["incident_type"] = "motor_vehicle"
        elif "slip" in lowered and "fall" in lowered:
            patch["incident_type"] = "slip_and_fall"
        elif "truck" in lowered:
            patch["incident_type"] = "truck_accident"
        elif "work" in lowered or "employer" in lowered:
            patch["incident_type"] = "workplace_incident"

    if not state.incident_summary:
        patch["incident_summary"] = compact_whitespace(text)[:500]

    if not state.incident_date_time:
        incident_date = _capture_after(r"(?:on|around)\s+([A-Za-z0-9,\-/ ]{3,40})", text)
        if incident_date:
            patch["incident_date_time"] = incident_date

    if not state.incident_location:
        location = _capture_after(r"(?:in|at|near)\s+([A-Za-z0-9,\- ]{3,60})", text)
        if location:
            patch["incident_location"] = location

    if not state.injury_status:
        if any(token in lowered for token in ["injury", "hurt", "pain", "fracture", "broken", "bleeding"]):
            patch["injury_status"] = "reported"
        elif "no injuries" in lowered:
            patch["injury_status"] = "denied"

    if not state.injury_summary and patch.get("injury_status") == "reported":
        patch["injury_summary"] = compact_whitespace(text)[:300]

    if not state.treatment_status:
        if any(token in lowered for token in ["hospital", "er", "doctor", "clinic", "treatment", "ambulance"]):
            patch["treatment_status"] = "treated_or_evaluated"
            patch["treatment_summary"] = compact_whitespace(text)[:300]
        elif "not yet" in lowered and "doctor" in lowered:
            patch["treatment_status"] = "not_yet_treated"

    if not state.represented_by_counsel:
        if any(token in lowered for token in ["i have a lawyer", "already represented", "attorney already"]):
            patch["represented_by_counsel"] = "yes"
        elif any(token in lowered for token in ["no lawyer", "not represented", "do not have a lawyer"]):
            patch["represented_by_counsel"] = "no"

    if "police report" in lowered:
        patch["police_report_status"] = "mentioned"

    if any(token in lowered for token in ["call me back", "callback", "call back later"]):
        patch["callback_requested"] = True

    phone_match = re.search(r"(\+?1?[\s\-().]*\d[\d\s\-().]{8,})", text)
    if phone_match and not state.best_callback_number:
        patch["best_callback_number"] = normalize_phone(phone_match.group(1))

    return patch


def merge_transcript_into_call(call: CallSession, text: str) -> dict[str, object]:
    patch = extract_state_patch(text, call.state)
    if patch:
        call.state.apply_patch(patch)
    return asdict(call.state)


def next_missing_fields(state: IntakeState) -> list[str]:
    fields = []
    for field_name in [
        "incident_type",
        "incident_date_time",
        "incident_location",
        "injury_status",
        "treatment_status",
        "represented_by_counsel",
    ]:
        if not getattr(state, field_name):
            fields.append(field_name)
    return fields
