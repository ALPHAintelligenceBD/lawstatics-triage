"""Realtime providers are normalized here so the rest of the app never depends on vendor event shapes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .intake import next_missing_fields
from .models import IntakeState
from .prompts import render_greeting
from .schemas import ProviderName, TenantConfig


@dataclass(slots=True)
class ProviderResponse:
    provider: str
    assistant_text: str
    metadata: dict[str, str]


class RealtimeProviderAdapter(Protocol):
    provider_name: ProviderName

    def build_reply(self, caller_text: str, state: IntakeState, config: TenantConfig) -> ProviderResponse:
        ...


def _build_next_question(state: IntakeState, config: TenantConfig) -> str:
    missing = next_missing_fields(state)
    if not missing:
        if state.urgency_level == "high":
            return (
                "Thank you. I have enough to mark this for urgent review and the firm should follow up quickly. "
                "If you have documents or photos, they can be uploaded after the call."
            )
        return (
            "Thank you. I have enough information for the firm to review. "
            "If there are any documents or photos, I can send an upload link after the call."
        )

    prompts = {
        "incident_type": "What type of accident or incident was it?",
        "incident_date_time": "About when did this happen?",
        "incident_location": "Where did this happen?",
        "injury_status": "Were there any injuries?",
        "treatment_status": "Have you received any medical treatment yet?",
        "represented_by_counsel": "Are you already represented by another lawyer?",
    }
    return prompts.get(missing[0], "Could you tell me a bit more about what happened?")


class BaseHeuristicAdapter:
    provider_name: ProviderName = ProviderName.OPENAI

    def build_reply(self, caller_text: str, state: IntakeState, config: TenantConfig) -> ProviderResponse:
        if not caller_text.strip():
            message = render_greeting(config)
        else:
            message = _build_next_question(state, config)
        return ProviderResponse(
            provider=self.provider_name.value,
            assistant_text=message,
            metadata={"mode": "heuristic_demo_adapter"},
        )


class OpenAIRealtimeAdapter(BaseHeuristicAdapter):
    provider_name = ProviderName.OPENAI


class GoogleRealtimeAdapter(BaseHeuristicAdapter):
    provider_name = ProviderName.GOOGLE


def get_provider_adapter(config: TenantConfig) -> RealtimeProviderAdapter:
    if config.provider_preference == ProviderName.GOOGLE:
        return GoogleRealtimeAdapter()
    return OpenAIRealtimeAdapter()
