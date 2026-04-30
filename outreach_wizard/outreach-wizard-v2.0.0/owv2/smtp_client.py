"""SMTP client wrapper with error normalization."""

from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


@dataclass
class SendResult:
    success: bool
    error_type: str | None = None
    error_message: str | None = None
    smtp_response: str | None = None


def _build_message(from_name: str, from_email: str, to_email: str, subject: str, body: str) -> MIMEMultipart:
    msg = MIMEMultipart("alternative")
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))
    return msg


def send_email_smtp(
    *,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_password: str,
    use_tls: bool,
    from_name: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
    timeout_sec: int = 20,
) -> SendResult:
    msg = _build_message(from_name, from_email, to_email, subject, body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=timeout_sec) as server:
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return SendResult(success=True, smtp_response="accepted")

    except smtplib.SMTPAuthenticationError as exc:
        return SendResult(False, "auth", str(exc))
    except smtplib.SMTPRecipientsRefused as exc:
        return SendResult(False, "recipient", str(exc))
    except smtplib.SMTPSenderRefused as exc:
        return SendResult(False, "sender", str(exc))
    except smtplib.SMTPDataError as exc:
        code = getattr(exc, "smtp_code", None)
        if code in {421, 450, 451, 452, 454}:
            return SendResult(False, "throttled", str(exc))
        return SendResult(False, "data", str(exc))
    except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError) as exc:
        return SendResult(False, "connection", str(exc))
    except TimeoutError as exc:
        return SendResult(False, "connection", str(exc))
    except Exception as exc:  # pragma: no cover - defensive fallback
        return SendResult(False, "unknown", str(exc))


def test_smtp_connection(
    *,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_password: str,
    use_tls: bool,
    timeout_sec: int = 15,
) -> SendResult:
    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=timeout_sec) as server:
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
            server.login(smtp_user, smtp_password)
        return SendResult(success=True, smtp_response="auth_ok")
    except smtplib.SMTPAuthenticationError as exc:
        return SendResult(False, "auth", str(exc))
    except Exception as exc:
        return SendResult(False, "connection", str(exc))

