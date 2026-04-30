"""
email_sender.py — SMTP Email Dispatcher
========================================

PURPOSE:
    This module handles the actual network transmission of an email.
    It connects to your email provider (Gmail, Outlook, etc.) over a
    secure TLS connection and dispatches the message.

WHY THIS IS A SEPARATE FILE:
    - Isolating SMTP logic means if you ever want to swap to a different
      email service (e.g. SendGrid API, Amazon SES), you only change THIS file.
    - The rest of the app (app.py, db.py) never needs to know HOW the email
      gets sent — they just call send_email() and check if it worked.

WHAT IT RETURNS:
    Always a dict: {"success": True/False, "error": "..." or None}
    The caller (app.py) uses this to decide whether to log the send or show an error.
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from config import (
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD,
    FROM_NAME, FROM_EMAIL,
)


def send_email(to_email: str, subject: str, body: str) -> dict:
    """
    Constructs a MIME email message and sends it via SMTP.

    Args:
        to_email: The recipient's email address (e.g. "lawyer@bigfirm.com")
        subject:  The subject line
        body:     The plain-text email body

    Returns:
        dict with keys:
            - "success" (bool): True if the email was sent, False if it failed.
            - "error" (str|None): Human-readable error message if success is False.
    """
    try:
        # ── Step 1: Build the email message ───────────────────────────────
        # MIME = Multipurpose Internet Mail Extensions. This is the standard
        # format that all email servers understand.
        msg = MIMEMultipart("alternative")

        # Set the "From" field that recipients see (e.g. "John Doe <john@co.com>")
        msg["From"]    = f"{FROM_NAME} <{FROM_EMAIL}>"

        # Set recipient and subject line
        msg["To"]      = to_email
        msg["Subject"] = subject

        # Attach the email body as plain text
        msg.attach(MIMEText(body, "plain"))

        # ── Step 2: Connect to SMTP server and send ───────────────────────
        # timeout=15 prevents the app from hanging forever if the network drops
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            # EHLO = "Extended Hello" — identifies us to the mail server
            server.ehlo()

            # STARTTLS = upgrades the connection to encrypted (TLS)
            # This is MANDATORY for Gmail, Outlook, and most providers
            server.starttls()

            # Authenticate with the credentials from .env
            server.login(SMTP_USER, SMTP_PASSWORD)

            # Actually dispatch the email over the network
            server.send_message(msg)

        # If we reach here without exceptions, the email was accepted by the server
        return {"success": True, "error": None}

    # ── Error Handling ────────────────────────────────────────────────────
    # Each except block catches a specific failure mode and returns a
    # clear error message instead of crashing the whole application.

    except smtplib.SMTPAuthenticationError:
        # Your SMTP_USER or SMTP_PASSWORD in .env is wrong
        return {
            "success": False,
            "error": "SMTP authentication failed. Check SMTP_USER and SMTP_PASSWORD in .env",
        }

    except smtplib.SMTPRecipientsRefused:
        # The receiving mail server rejected the destination address
        return {
            "success": False,
            "error": f"Recipient refused: {to_email}",
        }

    except Exception as e:
        # Catch-all for unexpected errors (DNS failure, firewall, timeout, etc.)
        return {"success": False, "error": str(e)}
