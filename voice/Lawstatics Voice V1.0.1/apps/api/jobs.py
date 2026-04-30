"""Background task definitions live here; V1 uses an inline runner so the workflow stays runnable locally."""

from __future__ import annotations

from .db import get_repository
from .packets import build_packet
from .schemas import EventType


class InlineJobRunner:
    def finalize_call(self, call_id: str) -> None:
        repo = get_repository()
        call = repo.get_call(call_id)
        if not call:
            return

        repo.add_event(call_id, EventType.PACKET_GENERATION_STARTED, "jobs", {})
        packet = build_packet(call)
        repo.store_packet(call_id, packet)


runner = InlineJobRunner()

