import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps"))

from api.db import InMemoryRepository
from api.intake import merge_transcript_into_call
from api.packets import build_packet
from api.rules import evaluate_state


class EndToEndCallFlowTests(unittest.TestCase):
    def test_simulated_call_generates_state_and_packet(self) -> None:
        repo = InMemoryRepository()
        call = repo.create_call("tenant_demo", "+15550001111", "+15551234567", "sid-xyz")
        config = repo.get_tenant_config(call.tenant_id)

        repo.add_transcript_segment(
            call.id,
            "caller",
            "My name is Maria Lopez. I was in a car accident on March 3 in Queens and my neck hurts. I went to the ER.",
            True,
        )
        merge_transcript_into_call(call, "My name is Maria Lopez. I was in a car accident on March 3 in Queens and my neck hurts. I went to the ER.")
        state_patch = evaluate_state(call.state, config)
        call.state.apply_patch(state_patch)
        packet = build_packet(call)
        repo.store_packet(call.id, packet)

        self.assertEqual(call.state.caller_name, "Maria Lopez")
        self.assertEqual(call.state.incident_type, "motor_vehicle")
        self.assertIn(call.id, repo.packets)
        self.assertIn("Maria Lopez", repo.packets[call.id].summary)


if __name__ == "__main__":
    unittest.main()
