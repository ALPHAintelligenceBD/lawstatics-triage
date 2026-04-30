"""Runtime configuration for Outreach Wizard V2."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


V2_DB_PATH = os.getenv("V2_DB_PATH", str(BASE_DIR / "data" / "outreach_v2.db"))
MAX_RETRIES = _env_int("V2_MAX_RETRIES", 3)
RETRY_BACKOFF_BASE_SEC = _env_float("V2_RETRY_BACKOFF_BASE_SEC", 2.0)

# Send cadence defaults for new runs.
DEFAULT_CADENCE_MIN_SEC = _env_int("V2_DEFAULT_CADENCE_MIN_SEC", 15)
DEFAULT_CADENCE_MAX_SEC = _env_int("V2_DEFAULT_CADENCE_MAX_SEC", 30)
DEFAULT_DAILY_CAP = _env_int("V2_DEFAULT_DAILY_CAP", 50)

# This text is always appended before send.
COMPLIANCE_FOOTER = os.getenv(
    "V2_COMPLIANCE_FOOTER",
    (
        "----\n"
        "If this is not relevant, reply with \"opt out\" and we will not contact you again.\n"
        "Outreach Wizard Team"
    ),
)

# Useful for tests to reduce run-time.
TEST_MODE = os.getenv("V2_TEST_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}

