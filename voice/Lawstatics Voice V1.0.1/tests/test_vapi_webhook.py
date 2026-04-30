"""Tests for the Vapi webhook adapter — simulates Vapi Server URL events."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps"))

from fastapi.testclient import TestClient

from api.main import app
from api.db import get_repository


client = TestClient(app)

# ── Helpers to build Vapi payloads ──────────────────────────────────────────


def _status_update_payload(vapi_call_id: str, status: str, caller_phone: str = "+15550009999") -> dict:
    return {
        "message": {
            "type": "status-update",
            "status": status,
            "call": {
                "id": vapi_call_id,
                "customer": {"number": caller_phone},
                "phoneNumber": {"number": "+15551234567"},
            },
        }
    }


def _transcript_payload(vapi_call_id: str, role: str, text: str, transcript_type: str = "final") -> dict:
    return {
        "message": {
            "type": "transcript",
            "role": role,
            "transcriptType": transcript_type,
            "transcript": text,
            "call": {"id": vapi_call_id},
        }
    }


def _end_of_call_payload(vapi_call_id: str, messages: list[dict] | None = None) -> dict:
    return {
        "message": {
            "type": "end-of-call-report",
            "endedReason": "hangup",
            "call": {"id": vapi_call_id},
            "artifact": {
                "transcript": "Full transcript text here",
                "messages": messages or [],
            },
        }
    }


def _tool_calls_payload(vapi_call_id: str) -> dict:
    return {
        "message": {
            "type": "tool-calls",
            "call": {"id": vapi_call_id},
            "toolCallList": [
                {"id": "tc_001", "name": "scheduleCallback", "parameters": {"time": "3pm"}},
            ],
        }
    }


class TestVapiWebhook(unittest.TestCase):
    def setUp(self) -> None:
        # Reset the repository between tests
        repo = get_repository()
        repo.calls.clear()
        repo.events.clear()
        repo.transcripts.clear()
        repo.packets.clear()
        repo.notifications.clear()

    def test_status_update_creates_call(self) -> None:
        """status-update with 'in-progress' should create a CallSession."""
        resp = client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-001", "in-progress"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertIn("call_id", data)

        repo = get_repository()
        call = repo.find_call_by_external_sid("vapi-call-001")
        self.assertIsNotNone(call)
        self.assertEqual(call.caller_phone, "+15550009999")

    def test_duplicate_status_update_does_not_duplicate(self) -> None:
        """Sending the same status-update twice should not create two calls."""
        client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-dup", "in-progress"))
        client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-dup", "in-progress"))

        repo = get_repository()
        matching = [c for c in repo.calls.values() if c.external_call_sid == "vapi-call-dup"]
        self.assertEqual(len(matching), 1)

    def test_transcript_updates_intake_state(self) -> None:
        """A final user transcript should trigger intake extraction and rules evaluation."""
        # First, create the call
        client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-002", "in-progress"))

        # Send a caller transcript
        resp = client.post("/v1/vapi/events", json=_transcript_payload(
            "vapi-call-002", "user",
            "My name is Maria Lopez. I was in a car accident on March 3 in Queens and my neck hurts.",
        ))
        self.assertEqual(resp.status_code, 200)

        repo = get_repository()
        call = repo.find_call_by_external_sid("vapi-call-002")
        self.assertEqual(call.state.caller_name, "Maria Lopez")
        self.assertEqual(call.state.incident_type, "motor_vehicle")
        self.assertEqual(call.state.injury_status, "reported")
        self.assertGreater(call.state.completeness_score, 0)
        self.assertGreater(call.state.confidence_score, 50)

    def test_assistant_transcript_does_not_trigger_intake(self) -> None:
        """An assistant transcript should be stored but not run intake extraction."""
        client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-003", "in-progress"))

        client.post("/v1/vapi/events", json=_transcript_payload(
            "vapi-call-003", "assistant",
            "I'm sorry to hear that. Were there any injuries?",
        ))

        repo = get_repository()
        call = repo.find_call_by_external_sid("vapi-call-003")
        # State should remain empty — intake only processes caller speech
        self.assertEqual(call.state.caller_name, "")
        self.assertEqual(call.state.incident_type, "")
        # But transcript should be stored
        self.assertTrue(len(repo.transcripts.get(call.id, [])) > 0)

    def test_end_of_call_generates_packet_and_notifications(self) -> None:
        """end-of-call-report should generate a DecisionPacket and dispatch notifications."""
        # Create call + add some intake data
        client.post("/v1/vapi/events", json=_status_update_payload("vapi-call-004", "in-progress"))
        client.post("/v1/vapi/events", json=_transcript_payload(
            "vapi-call-004", "user",
            "My name is John Doe. I was rear ended on January 3 in Brooklyn. "
            "My back hurts and I went to the hospital. I don't have a lawyer.",
        ))

        # End the call
        resp = client.post("/v1/vapi/events", json=_end_of_call_payload("vapi-call-004"))
        self.assertEqual(resp.status_code, 200)

        repo = get_repository()
        call = repo.find_call_by_external_sid("vapi-call-004")

        # Call should be completed
        self.assertEqual(call.status.value, "completed")

        # Packet should exist
        self.assertIn(call.id, repo.packets)
        packet = repo.packets[call.id]
        self.assertIn("John Doe", packet.summary)

        # Notifications should have been dispatched (medium urgency → 1 notification)
        notifications = repo.notifications.get(call.id, [])
        self.assertGreater(len(notifications), 0)

    def test_tool_calls_acknowledged(self) -> None:
        """tool-calls should return results with acknowledged status."""
        resp = client.post("/v1/vapi/events", json=_tool_calls_payload("vapi-call-005"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("results", data)
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["name"], "scheduleCallback")

    def test_unknown_event_acknowledged(self) -> None:
        """Unknown event types should return 200 OK without errors."""
        resp = client.post("/v1/vapi/events", json={
            "message": {"type": "speech-update", "status": "started", "role": "assistant"},
        })
        self.assertEqual(resp.status_code, 200)

    def test_full_call_lifecycle(self) -> None:
        """End-to-end: start → transcript → more transcript → end → packet + notifications."""
        vapi_id = "vapi-full-lifecycle"

        # 1. Call starts
        client.post("/v1/vapi/events", json=_status_update_payload(vapi_id, "in-progress", "+15550001111"))

        # 2. Caller speaks
        client.post("/v1/vapi/events", json=_transcript_payload(
            vapi_id, "user",
            "Hi, my name is Jane Smith. I was in a car accident on March 1 in Manhattan.",
        ))

        # 3. Assistant responds (should NOT update intake)
        client.post("/v1/vapi/events", json=_transcript_payload(
            vapi_id, "assistant",
            "I'm sorry to hear that, Jane. Were there any injuries?",
        ))

        # 4. Caller responds with more info
        client.post("/v1/vapi/events", json=_transcript_payload(
            vapi_id, "user",
            "Yes, I have a possible spinal fracture. I went to the ER.",
        ))

        # 5. Call ends
        client.post("/v1/vapi/events", json=_end_of_call_payload(vapi_id))

        repo = get_repository()
        call = repo.find_call_by_external_sid(vapi_id)

        # Verify final state
        self.assertEqual(call.state.caller_name, "Jane Smith")
        self.assertEqual(call.state.incident_type, "motor_vehicle")
        self.assertEqual(call.state.injury_status, "reported")
        self.assertEqual(call.state.treatment_status, "treated_or_evaluated")
        self.assertEqual(call.status.value, "completed")

        # Verify packet
        self.assertIn(call.id, repo.packets)
        self.assertIn("Jane Smith", repo.packets[call.id].summary)

        # Verify urgency is HIGH (spinal fracture keyword)
        self.assertEqual(call.state.urgency_level, "high")

        # HIGH urgency → 2 notifications
        notifications = repo.notifications.get(call.id, [])
        self.assertEqual(len(notifications), 2)


if __name__ == "__main__":
    unittest.main()
