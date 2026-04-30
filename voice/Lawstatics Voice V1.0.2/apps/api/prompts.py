"""Prompt text stays in one file so tone and behavior can be edited without hunting through the repo."""

from __future__ import annotations

from .models import IntakeState
from .schemas import TenantConfig


GREETING_TEMPLATE = (
    "{intro_disclosure} Please tell me briefly what happened, and I will gather details for the firm."
)

SYSTEM_PROMPT_TEMPLATE = """
You are a personal injury intake voice assistant for {firm_name}.
Your job is to sound calm, clear, and conversational while collecting the facts the firm needs.

Constraints:
- You are an automated assistant, not a lawyer.
- Do not give legal advice.
- Keep the caller engaged and ask one focused question at a time.
- If the system flags high urgency, acknowledge that the firm should follow up quickly.

Current structured state:
{state_snapshot}
""".strip()


def render_greeting(config: TenantConfig) -> str:
    return GREETING_TEMPLATE.format(intro_disclosure=config.intro_disclosure)


def build_system_prompt(config: TenantConfig, state: IntakeState) -> str:
    return SYSTEM_PROMPT_TEMPLATE.format(
        firm_name=config.display_name,
        state_snapshot=state,
    )
