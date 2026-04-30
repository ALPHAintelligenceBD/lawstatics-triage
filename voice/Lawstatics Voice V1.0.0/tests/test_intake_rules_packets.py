import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps"))

from api.intake import extract_state_patch
from api.models import CallSession, IntakeState
from api.packets import build_packet
from api.rules import evaluate_state
from api.schemas import TenantConfig


class IntakeRulesPacketsTests(unittest.TestCase):
    def test_state_patch_extracts_core_fields(self) -> None:
        state = IntakeState()
        patch = extract_state_patch(
            "My name is John Doe. I was rear ended on January 3 in Queens. My back hurts and I went to the hospital.",
            state,
        )
        self.assertEqual(patch["caller_name"], "John Doe")
        self.assertEqual(patch["incident_type"], "motor_vehicle")
        self.assertEqual(patch["injury_status"], "reported")
        self.assertEqual(patch["treatment_status"], "treated_or_evaluated")

    def test_rules_raise_urgency_for_severe_keywords(self) -> None:
        config = TenantConfig(tenant_id="tenant_demo", display_name="Demo")
        state = IntakeState(
            incident_type="motor_vehicle",
            incident_date_time="January 3",
            incident_location="Queens",
            injury_status="reported",
            injury_summary="possible spinal fracture",
            represented_by_counsel="no",
        )
        patch = evaluate_state(state, config)
        self.assertEqual(patch["urgency_level"], "high")
        self.assertEqual(patch["escalation_recommendation"], "urgent_callback")

    def test_packet_contains_summary_and_next_step(self) -> None:
        call = CallSession(
            id="call_demo",
            tenant_id="tenant_demo",
            external_call_sid="twilio123",
            caller_phone="+15550001111",
            called_number="+15551234567",
        )
        call.state.caller_name = "Jane"
        call.state.incident_type = "motor_vehicle"
        call.state.incident_location = "Brooklyn"
        call.state.incident_date_time = "February 1"
        call.state.injury_status = "reported"
        call.state.treatment_status = "treated_or_evaluated"
        call.state.urgency_level = "medium"
        call.state.escalation_recommendation = "priority_review"
        call.state.next_action = "prepare_packet_for_review"
        packet = build_packet(call)
        self.assertIn("Jane reported", packet.summary)
        self.assertEqual(packet.recommended_next_step, "prepare_packet_for_review")


if __name__ == "__main__":
    unittest.main()
