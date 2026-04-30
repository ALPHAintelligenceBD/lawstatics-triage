"""Application bootstrap stays intentionally short; the interesting logic lives in the workflow modules."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .admin import router as admin_router
from .auth import router as auth_router
from .config import settings
from .db import get_repository
from .realtime import router as realtime_router
from .telephony import router as telephony_router
from .uploads import router as uploads_router


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(telephony_router)
    app.include_router(realtime_router)
    app.include_router(admin_router)
    app.include_router(uploads_router)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "app": settings.app_name, "environment": settings.environment}

    @app.get("/v1/calls")
    def list_calls() -> list[dict]:
        return [asdict(call) for call in get_repository().list_calls()]

    @app.get("/v1/calls/{call_id}")
    def get_call(call_id: str) -> dict:
        call = get_repository().get_call(call_id)
        return asdict(call) if call else {"ok": False, "reason": "call_not_found"}

    @app.get("/v1/calls/{call_id}/events")
    def get_events(call_id: str) -> list[dict]:
        return [asdict(item) for item in get_repository().events.get(call_id, [])]

    @app.get("/v1/calls/{call_id}/transcript")
    def get_transcript(call_id: str) -> list[dict]:
        return [asdict(item) for item in get_repository().transcripts.get(call_id, [])]

    @app.get("/v1/calls/{call_id}/state")
    def get_state(call_id: str) -> dict:
        call = get_repository().get_call(call_id)
        return asdict(call.state) if call else {"ok": False, "reason": "call_not_found"}

    @app.get("/v1/calls/{call_id}/packet")
    def get_packet(call_id: str) -> dict:
        packet = get_repository().packets.get(call_id)
        return asdict(packet) if packet else {"ok": False, "reason": "packet_not_found"}

    return app


app = create_app()
