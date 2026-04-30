"""Small shared helpers stay here; business logic stays in its own modules."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from typing import Any


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 10:
        return f"+1{digits}"
    if digits.startswith("1") and len(digits) == 11:
        return f"+{digits}"
    return value.strip()


def compact_whitespace(value: str) -> str:
    return " ".join((value or "").split())


def sign_payload(secret: str, payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(raw + b"." + signature).decode("utf-8")


def verify_payload(secret: str, token: str) -> dict[str, Any]:
    decoded = base64.urlsafe_b64decode(token.encode("utf-8"))
    raw, signature = decoded.rsplit(b".", 1)
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise ValueError("Invalid signature.")
    return json.loads(raw.decode("utf-8"))
