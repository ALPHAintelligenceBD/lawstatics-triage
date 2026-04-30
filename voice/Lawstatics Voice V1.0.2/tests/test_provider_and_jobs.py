import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps"))

from api.db import InMemoryRepository
from api.jobs import InlineJobRunner
from api.models import IntakeState
from api.providers import GoogleRealtimeAdapter, OpenAIRealtimeAdapter, get_provider_adapter
from api.schemas import ProviderName, TenantConfig


class ProviderAndJobsTests(unittest.TestCase):
    def test_provider_switches_by_config(self) -> None:
        google_config = TenantConfig(
            tenant_id="tenant_demo",
            display_name="Demo",
            provider_preference=ProviderName.GOOGLE,
        )
        openai_config = TenantConfig(
            tenant_id="tenant_demo",
            display_name="Demo",
            provider_preference=ProviderName.OPENAI,
        )
        self.assertIsInstance(get_provider_adapter(google_config), GoogleRealtimeAdapter)
        self.assertIsInstance(get_provider_adapter(openai_config), OpenAIRealtimeAdapter)

    def test_provider_asks_for_missing_fields(self) -> None:
        config = TenantConfig(tenant_id="tenant_demo", display_name="Demo")
        adapter = get_provider_adapter(config)
        reply = adapter.build_reply("I got hurt", IntakeState(), config)
        self.assertIn("What type of accident", reply.assistant_text)

    def test_finalize_call_stores_packet(self) -> None:
        repo = InMemoryRepository()
        call = repo.create_call("tenant_demo", "+15550001111", "+15551234567", "sid-1")
        call.state.incident_type = "motor_vehicle"
        call.state.incident_date_time = "March 4"
        call.state.incident_location = "Queens"
        call.state.injury_status = "reported"
        call.state.represented_by_counsel = "no"
        call.state.next_action = "prepare_packet_for_review"
        runner = InlineJobRunner()

        # The inline runner uses the module-level repository in the app. This test verifies packet logic
        # through the same code path by temporarily copying the call data into that repository surface.
        from api.db import repository
        repository.calls[call.id] = call
        repository.events[call.id] = []
        runner.finalize_call(call.id)
        self.assertIn(call.id, repository.packets)


if __name__ == "__main__":
    unittest.main()
