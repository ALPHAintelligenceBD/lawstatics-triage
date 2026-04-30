"""Auth is intentionally simple in V1 so tenant review/config workflows can be exercised quickly."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, Header, HTTPException

from .config import settings
from .db import get_repository
from .schemas import LoginRequest
from .utils import sign_payload, verify_payload


router = APIRouter(prefix="/v1/auth", tags=["auth"])


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    token = authorization.split(" ", 1)[1]
    payload = verify_payload(settings.signing_secret, token)
    repo = get_repository()
    user = repo.users.get(payload["email"])
    if not user:
        raise HTTPException(status_code=401, detail="Unknown user.")
    return asdict(user)


@router.post("/login")
def login(request: LoginRequest) -> dict:
    repo = get_repository()
    user = repo.users.get(request.email)
    if not user or user.password != request.password:
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    token = sign_payload(settings.signing_secret, {"email": user.email, "tenant_id": user.tenant_id})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout")
def logout() -> dict:
    return {"ok": True}


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)) -> dict:
    return current_user

