"""Twilio-specific HTTP entrypoints stay together so PSTN behavior is easy to change later."""

from __future__ import annotations

from xml.sax.saxutils import escape

from fastapi import APIRouter, Request, Response
from twilio.jwt.access_token import AccessToken
from twilio.jwt.access_token.grants import VoiceGrant

from .config import settings
from .db import get_repository
from .schemas import CallStatus, EventType


router = APIRouter(prefix="/v1/telephony/twilio", tags=["telephony"])


@router.post("/inbound")
async def inbound_call(request: Request) -> Response:
    form = await request.form()
    caller_phone = str(form.get("From", ""))
    called_number = str(form.get("To", settings.twilio_voice_number))
    external_call_sid = str(form.get("CallSid", "demo-call-sid"))

    repo = get_repository()
    tenant = repo.get_tenant_by_phone(called_number)
    call = repo.create_call(
        tenant_id=tenant.id,
        caller_phone=caller_phone,
        called_number=called_number,
        external_call_sid=external_call_sid,
    )
    repo.add_event(call.id, EventType.CALL_ANSWERED, "twilio", {"caller_phone": caller_phone})

    # Stream URL points to our realtime WebSocket — the AI owns the greeting, no <Say> here.
    stream_url = escape(f"{settings.websocket_base_url}/v1/realtime/calls/{call.id}/media")
    xml = f"""<Response>
  <Connect>
    <Stream url="{stream_url}" />
  </Connect>
</Response>""".strip()
    return Response(content=xml, media_type="application/xml")


@router.post("/status")
async def call_status(request: Request) -> dict:
    form = await request.form()
    external_call_sid = str(form.get("CallSid", ""))
    status_value = str(form.get("CallStatus", "completed"))

    repo = get_repository()
    call = repo.find_call_by_external_sid(external_call_sid)
    if not call:
        return {"ok": False, "reason": "call_not_found"}

    if status_value in {item.value for item in CallStatus}:
        repo.update_call_status(call.id, CallStatus(status_value))
    else:
        repo.update_call_status(call.id, CallStatus.COMPLETED)
    if call.status == CallStatus.COMPLETED:
        repo.add_event(call.id, EventType.CALL_ENDED, "twilio", {"status": status_value})
    return {"ok": True, "call_id": call.id, "status": call.status.value}


@router.post("/token")
def get_client_token() -> dict:
    """Generate a Twilio Access Token for the browser phone (Twilio Client JS SDK)."""
    token = AccessToken(
        settings.twilio_account_sid,
        settings.twilio_api_key,
        settings.twilio_api_secret,
        identity="test-client",
        ttl=3600,
    )
    voice_grant = VoiceGrant(
        outgoing_application_sid=settings.twilio_twiml_app_sid,
        incoming_allow=True,
    )
    token.add_grant(voice_grant)
    return {"token": token.to_jwt()}

