"""Application settings live in one file so environment-dependent behavior is easy to audit."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv(override=True)


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Lawstatics Voice V1.0.0")
    environment: str = os.getenv("ENVIRONMENT", "development")
    debug: bool = _as_bool(os.getenv("DEBUG"), default=True)
    trace_enabled: bool = _as_bool(os.getenv("TRACE_ENABLED"), default=True)
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    api_base_url: str = os.getenv("API_BASE_URL", "http://localhost:8000")
    public_app_url: str = os.getenv("PUBLIC_APP_URL", "http://localhost:3000")
    websocket_base_url: str = os.getenv("WEBSOCKET_BASE_URL", "ws://localhost:8000")
    signing_secret: str = os.getenv("SIGNING_SECRET", "replace-me")

    default_provider: str = os.getenv("DEFAULT_PROVIDER", "openai")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_realtime_model: str = os.getenv("OPENAI_REALTIME_MODEL", "")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    google_realtime_model: str = os.getenv("GOOGLE_REALTIME_MODEL", "")

    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_api_key: str = os.getenv("TWILIO_API_KEY", "")
    twilio_api_secret: str = os.getenv("TWILIO_API_SECRET", "")
    twilio_voice_number: str = os.getenv("TWILIO_VOICE_NUMBER", "+15551234567")

    vapi_api_key: str = os.getenv("VAPI_API_KEY", "")           # ← paste your key here later
    vapi_server_secret: str = os.getenv("VAPI_SERVER_SECRET", "")

    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/lawstatics_voice",
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    object_storage_endpoint: str = os.getenv("OBJECT_STORAGE_ENDPOINT", "http://localhost:9000")
    object_storage_bucket: str = os.getenv("OBJECT_STORAGE_BUCKET", "lawstatics-voice")
    object_storage_access_key: str = os.getenv("OBJECT_STORAGE_ACCESS_KEY", "minioadmin")
    object_storage_secret_key: str = os.getenv("OBJECT_STORAGE_SECRET_KEY", "minioadmin")

    twilio_twiml_app_sid: str = os.getenv("TWILIO_TWIML_APP_SID", "")

    demo_admin_email: str = os.getenv("DEMO_ADMIN_EMAIL", "admin@lawstatics.local")
    demo_admin_password: str = os.getenv("DEMO_ADMIN_PASSWORD", "change-me")


settings = Settings()
