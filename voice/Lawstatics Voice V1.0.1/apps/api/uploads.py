"""Document request and upload-link handling stay together because the caller-facing flow is one workflow."""

from __future__ import annotations

from fastapi import APIRouter

from .config import settings
from .db import get_repository
from .schemas import EventType, UploadCompleteRequest, UploadSessionRequest, new_id, utc_now
from .utils import sign_payload, verify_payload


router = APIRouter(prefix="/v1", tags=["uploads"])


@router.post("/calls/{call_id}/request-documents")
def request_documents(call_id: str) -> dict:
    repo = get_repository()
    call = repo.get_call(call_id)
    if not call:
        return {"ok": False, "reason": "call_not_found"}

    payload = {"call_id": call_id, "issued_at": utc_now()}
    token = sign_payload(settings.signing_secret, payload)
    document_request = repo.create_document_request(call_id, token, "sms")
    upload_link = f"{settings.public_app_url}/upload?token={token}"
    repo.add_event(call_id, EventType.SMS_SENT, "twilio_sms", {"upload_link": upload_link})
    return {
        "ok": True,
        "document_request_id": document_request.id,
        "upload_link": upload_link,
    }


@router.post("/uploads/session")
def create_upload_session(request: UploadSessionRequest) -> dict:
    token = sign_payload(
        settings.signing_secret,
        {"call_id": request.call_id, "filename": request.filename, "issued_at": utc_now()},
    )
    storage_key = f"{request.call_id}/{new_id('file')}-{request.filename}"
    return {
        "ok": True,
        "token": token,
        "storage_key": storage_key,
    }


@router.post("/uploads/complete")
def complete_upload(request: UploadCompleteRequest) -> dict:
    payload = verify_payload(settings.signing_secret, request.token)
    repo = get_repository()
    document = repo.add_uploaded_document(
        payload["call_id"],
        request.filename,
        request.size_bytes,
        f"{payload['call_id']}/{request.filename}",
    )
    return {"ok": True, "document_id": document.id, "storage_key": document.storage_key}
