"""The realtime module owns live orchestration — Twilio Media Stream ↔ OpenAI Realtime API relay."""

from __future__ import annotations

import asyncio
import json

import websockets
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .config import settings
from .db import get_repository
from .intake import merge_transcript_into_call
from .jobs import runner
from .prompts import build_system_prompt
from .rules import evaluate_state
from .schemas import EventType


router = APIRouter(prefix="/v1/realtime", tags=["realtime"])


@router.websocket("/calls/{call_id}/media")
async def media_socket(websocket: WebSocket, call_id: str) -> None:
    await websocket.accept()
    repo = get_repository()
    call = repo.get_call(call_id)
    if not call:
        await websocket.send_json({"error": "call_not_found"})
        await websocket.close(code=4404)
        return

    repo.add_event(call_id, EventType.MEDIA_CONNECTED, "realtime", {})
    config = repo.get_tenant_config(call.tenant_id)

    stream_sid: str | None = None

    openai_url = f"wss://api.openai.com/v1/realtime?model={settings.openai_realtime_model}"
    openai_headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "OpenAI-Beta": "realtime=v1",
    }

    try:
        async with websockets.connect(openai_url, additional_headers=openai_headers) as openai_ws:
            # ── Configure the OpenAI Realtime session ──────────────────────────────────
            system_prompt = build_system_prompt(config, call.state)
            await openai_ws.send(json.dumps({
                "type": "session.update",
                "session": {
                    "modalities": ["text", "audio"],
                    "instructions": system_prompt,
                    "voice": "alloy",
                    "input_audio_format": "g711_ulaw",
                    "output_audio_format": "g711_ulaw",
                    "input_audio_transcription": {"model": "whisper-1"},
                    "turn_detection": {
                        "type": "server_vad",
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 500,
                    },
                },
            }))

            # ── Task 1: Twilio → OpenAI (inbound caller audio) ────────────────────────
            async def receive_from_twilio() -> None:
                nonlocal stream_sid
                try:
                    while True:
                        raw = await websocket.receive_text()
                        msg = json.loads(raw)
                        event = msg.get("event", "")

                        if event == "start":
                            stream_sid = msg["start"]["streamSid"]
                            repo.add_event(
                                call_id, EventType.CALL_ANSWERED, "twilio",
                                {"stream_sid": stream_sid},
                            )

                        elif event == "media":
                            # Forward raw mulaw audio to OpenAI — no conversion needed
                            # because we configured g711_ulaw on both ends.
                            payload = msg["media"]["payload"]
                            await openai_ws.send(json.dumps({
                                "type": "input_audio_buffer.append",
                                "audio": payload,
                            }))

                        elif event == "stop":
                            repo.add_event(call_id, EventType.CALL_ENDED, "realtime", {})
                            runner.finalize_call(call_id)
                            break

                except WebSocketDisconnect:
                    repo.add_event(call_id, EventType.MEDIA_DISCONNECTED, "realtime", {})

            # ── Task 2: OpenAI → Twilio (AI audio + transcript events) ────────────────
            async def receive_from_openai() -> None:
                try:
                    async for raw in openai_ws:
                        msg = json.loads(raw)
                        msg_type = msg.get("type", "")

                        # Stream audio from AI back to the caller over Twilio
                        if msg_type == "response.audio.delta":
                            delta = msg.get("delta", "")
                            if delta and stream_sid:
                                await websocket.send_json({
                                    "event": "media",
                                    "streamSid": stream_sid,
                                    "media": {"payload": delta},
                                })

                        # Caller transcription complete — run intake + rules
                        elif msg_type == "conversation.item.input_audio_transcription.completed":
                            transcript = msg.get("transcript", "").strip()
                            if transcript:
                                repo.add_event(
                                    call_id, EventType.CALLER_SPEECH_STOPPED, "realtime",
                                    {"transcript": transcript},
                                )
                                repo.add_transcript_segment(call_id, "caller", transcript, True)
                                merge_transcript_into_call(call, transcript)
                                state_patch = evaluate_state(call.state, config)
                                repo.update_call_state(call_id, state_patch)
                                repo.add_event(
                                    call_id, EventType.RULE_EVALUATED, "rules",
                                    {"patch": state_patch},
                                )
                                if call.state.urgency_level == "high":
                                    repo.add_event(
                                        call_id, EventType.ESCALATION_TRIGGERED, "rules",
                                        {"recommendation": call.state.escalation_recommendation},
                                    )

                        # AI transcript complete — log it
                        elif msg_type == "response.audio_transcript.done":
                            transcript = msg.get("transcript", "").strip()
                            if transcript:
                                repo.add_transcript_segment(
                                    call_id, "assistant", transcript, True,
                                )

                        elif msg_type == "error":
                            repo.add_event(call_id, EventType.PROVIDER_ERROR, "openai", msg)

                except Exception as exc:
                    repo.add_event(
                        call_id, EventType.SYSTEM_ERROR, "openai", {"error": str(exc)},
                    )

            # ── Run both directions concurrently, stop when either finishes ──────────
            twilio_task = asyncio.create_task(receive_from_twilio())
            openai_task = asyncio.create_task(receive_from_openai())
            _done, pending = await asyncio.wait(
                [twilio_task, openai_task],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()

    except Exception as exc:
        repo.add_event(
            call_id, EventType.SYSTEM_ERROR, "realtime", {"error": str(exc)},
        )
