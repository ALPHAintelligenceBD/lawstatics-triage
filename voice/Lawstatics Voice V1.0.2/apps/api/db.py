"""The repository starts in-memory for local development, but its surface matches a persistent store."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .config import settings
from .models import (
    CallEventRecord,
    CallSession,
    DecisionPacket,
    DocumentRequest,
    NotificationRecord,
    TranscriptSegmentRecord,
    UploadedDocument,
    build_seed_tenant,
    build_seed_user,
)
from .schemas import CallStatus, EventType, new_id, utc_now
from .utils import normalize_phone


class InMemoryRepository:
    def __init__(self) -> None:
        self.tenants: dict[str, Any] = {}
        self.users: dict[str, Any] = {}
        self.calls: dict[str, CallSession] = {}
        self.events: dict[str, list[CallEventRecord]] = {}
        self.transcripts: dict[str, list[TranscriptSegmentRecord]] = {}
        self.packets: dict[str, DecisionPacket] = {}
        self.document_requests: dict[str, list[DocumentRequest]] = {}
        self.uploaded_documents: dict[str, list[UploadedDocument]] = {}
        self.notifications: dict[str, list[NotificationRecord]] = {}
        self._seed()

    def _seed(self) -> None:
        tenant = build_seed_tenant(settings.twilio_voice_number)
        user = build_seed_user(tenant.id, settings.demo_admin_email, settings.demo_admin_password)
        self.tenants[tenant.id] = tenant
        self.users[user.email] = user

    def list_calls(self) -> list[CallSession]:
        return sorted(self.calls.values(), key=lambda item: item.updated_at, reverse=True)

    def get_call(self, call_id: str) -> CallSession | None:
        return self.calls.get(call_id)

    def find_call_by_external_sid(self, external_call_sid: str) -> CallSession | None:
        for call in self.calls.values():
            if call.external_call_sid == external_call_sid:
                return call
        return None

    def get_tenant(self, tenant_id: str) -> Any:
        return self.tenants[tenant_id]

    def get_tenant_by_phone(self, number: str) -> Any:
        normalized = normalize_phone(number)
        for tenant in self.tenants.values():
            for item in tenant.phone_numbers:
                if normalize_phone(item.number) == normalized:
                    return tenant
        return next(iter(self.tenants.values()))

    def get_tenant_config(self, tenant_id: str) -> Any:
        return self.tenants[tenant_id].config

    def update_tenant_config(self, tenant_id: str, patch: dict[str, Any]) -> Any:
        config = self.tenants[tenant_id].config
        for key, value in patch.items():
            if hasattr(config, key):
                setattr(config, key, value)
        return config

    def create_call(self, tenant_id: str, caller_phone: str, called_number: str, external_call_sid: str) -> CallSession:
        call = CallSession(
            id=new_id("call"),
            tenant_id=tenant_id,
            external_call_sid=external_call_sid,
            caller_phone=normalize_phone(caller_phone),
            called_number=normalize_phone(called_number),
            status=CallStatus.ACTIVE,
        )
        call.state.caller_phone = normalize_phone(caller_phone)
        call.state.best_callback_number = normalize_phone(caller_phone)
        self.calls[call.id] = call
        self.events[call.id] = []
        self.transcripts[call.id] = []
        self.document_requests[call.id] = []
        self.uploaded_documents[call.id] = []
        self.add_event(call.id, EventType.CALL_STARTED, "telephony", {"external_call_sid": external_call_sid})
        return call

    def update_call_status(self, call_id: str, status: CallStatus | str) -> CallSession:
        call = self.calls[call_id]
        call.status = CallStatus(status)
        call.updated_at = utc_now()
        return call

    def add_event(self, call_id: str, event_type: EventType | str, source: str, payload: dict[str, Any]) -> CallEventRecord:
        event = CallEventRecord(
            id=new_id("evt"),
            call_id=call_id,
            event_type=str(event_type),
            source=source,
            payload=payload,
        )
        self.events.setdefault(call_id, []).append(event)
        call = self.calls.get(call_id)
        if call:
            call.updated_at = event.created_at
        return event

    def add_transcript_segment(self, call_id: str, speaker: str, text: str, is_final: bool) -> TranscriptSegmentRecord:
        segment = TranscriptSegmentRecord(
            id=new_id("trn"),
            call_id=call_id,
            speaker=speaker,
            text=text,
            is_final=is_final,
        )
        self.transcripts.setdefault(call_id, []).append(segment)
        self.add_event(
            call_id,
            EventType.TRANSCRIPT_FINAL if is_final else EventType.TRANSCRIPT_PARTIAL,
            "transcript",
            {"speaker": speaker, "text": text},
        )
        return segment

    def update_call_state(self, call_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        call = self.calls[call_id]
        call.state.apply_patch(patch)
        call.updated_at = utc_now()
        self.add_event(call_id, EventType.STATE_UPDATED, "state", {"patch": patch})
        return asdict(call.state)

    def store_packet(self, call_id: str, packet: DecisionPacket) -> DecisionPacket:
        self.packets[call_id] = packet
        self.add_event(call_id, EventType.PACKET_GENERATED, "packets", {"packet_id": packet.id})
        return packet

    def create_document_request(self, call_id: str, token: str, channel: str) -> DocumentRequest:
        request = DocumentRequest(id=new_id("docreq"), call_id=call_id, token=token, channel=channel)
        self.document_requests.setdefault(call_id, []).append(request)
        self.add_event(call_id, EventType.DOCUMENT_REQUESTED, "uploads", {"channel": channel})
        return request

    def add_uploaded_document(self, call_id: str, filename: str, size_bytes: int, storage_key: str) -> UploadedDocument:
        document = UploadedDocument(
            id=new_id("doc"),
            call_id=call_id,
            filename=filename,
            size_bytes=size_bytes,
            storage_key=storage_key,
        )
        self.uploaded_documents.setdefault(call_id, []).append(document)
        self.add_event(call_id, EventType.DOCUMENT_UPLOADED, "uploads", {"filename": filename, "size_bytes": size_bytes})
        return document

    def store_notification(self, call_id: str, notification: NotificationRecord) -> NotificationRecord:
        self.notifications.setdefault(call_id, []).append(notification)
        self.add_event(call_id, EventType.NOTIFICATION_SENT, "notifications", {
            "tier": notification.tier, "channel": notification.channel, "recipient": notification.recipient,
        })
        return notification


repository = InMemoryRepository()


def get_repository() -> InMemoryRepository:
    return repository
