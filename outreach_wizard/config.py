"""
config.py — Configuration Loader for Outreach Wizard
====================================================

PURPOSE:
    This file reads your settings from the `.env` file and makes them available
    as simple Python variables that the rest of the application imports.

WHY THIS FILE EXISTS:
    - Passwords and API keys should NEVER be hardcoded in source code.
    - Having one single config file means if a setting changes, you only fix it
      in one place, not across 5 different files.

HOW TO USE:
    1. Copy `.env.example` to `.env`
    2. Fill in your actual values in `.env`
    3. This file reads them automatically when the app starts.
"""
import os
from dotenv import load_dotenv

# ── Load the .env file ─────────────────────────────────────────────────────
# This call reads the `.env` file in the project root and injects all
# key=value pairs into os.environ, so os.getenv() can retrieve them below.
load_dotenv()


# ── Your Company Identity ──────────────────────────────────────────────────
# These are used in email signatures and the "From" header.
# The LLM (Codex/Opus) also references these when drafting emails.
COMPANY_NAME    = os.getenv("COMPANY_NAME", "Your Company")
REP_NAME        = os.getenv("REP_NAME", "Your Name")
REP_PHONE       = os.getenv("REP_PHONE", "")
COMPANY_WEBSITE = os.getenv("COMPANY_WEBSITE", "")


# ── Database Configuration ─────────────────────────────────────────────────
# Path to the single SQLite file that stores ALL application state.
# Default location: data/outreach.db (created automatically on first run).
DB_PATH = os.getenv("DB_PATH", "data/outreach.db")


# ── Email Sending (SMTP) Configuration ─────────────────────────────────────
# These credentials are used to connect to your email provider and send emails.
# See DEPLOYMENT.md for Gmail / Outlook setup instructions.
EMAIL_BACKEND  = os.getenv("EMAIL_BACKEND", "smtp")       # Only 'smtp' supported currently
SMTP_HOST      = os.getenv("SMTP_HOST", "smtp.gmail.com")  # Mail server address
SMTP_PORT      = int(os.getenv("SMTP_PORT", "587"))         # 587 = standard TLS port
SMTP_USER      = os.getenv("SMTP_USER", "")                 # Your email login
SMTP_PASSWORD  = os.getenv("SMTP_PASSWORD", "")             # App Password (NOT main password)

# What recipients see in their inbox
FROM_NAME      = os.getenv("FROM_NAME", REP_NAME)           # e.g. "John Doe"
FROM_EMAIL     = os.getenv("FROM_EMAIL", SMTP_USER)         # e.g. "john@company.com"
