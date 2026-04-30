"""Send a single live SMTP smoke-test email."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from owv2.smtp_client import send_email_smtp


def main() -> int:
    parser = argparse.ArgumentParser(description="SMTP live smoke test for Outreach Wizard V2")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=587)
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--from-name", required=True)
    parser.add_argument("--from-email", required=True)
    parser.add_argument("--to-email", required=True)
    parser.add_argument("--tls", action="store_true", default=True)
    args = parser.parse_args()

    now = datetime.now(timezone.utc).isoformat()
    subject = f"[Smoke Test] Outreach Wizard V2 {now}"
    body = (
        "This is a live SMTP smoke test from Outreach Wizard V2.\n\n"
        "If this is not relevant, reply with \"opt out\" and we will not contact you again.\n"
        "Outreach Wizard Team"
    )

    result = send_email_smtp(
        smtp_host=args.host,
        smtp_port=args.port,
        smtp_user=args.user,
        smtp_password=args.password,
        use_tls=args.tls,
        from_name=args.from_name,
        from_email=args.from_email,
        to_email=args.to_email,
        subject=subject,
        body=body,
    )

    if result.success:
        print("SMTP smoke test: SUCCESS")
        return 0

    print(f"SMTP smoke test: FAILED ({result.error_type}) {result.error_message}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

