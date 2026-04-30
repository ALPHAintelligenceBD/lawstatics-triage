"""Background send orchestration for campaign runs."""

from __future__ import annotations

import random
import threading
import time
from datetime import datetime, timezone
from typing import Callable

from owv2.config import COMPLIANCE_FOOTER, MAX_RETRIES, RETRY_BACKOFF_BASE_SEC, TEST_MODE
from owv2 import db
from owv2.security import decrypt_secret
from owv2.smtp_client import SendResult, send_email_smtp


def _append_footer(body: str) -> str:
    base = body.strip()
    footer = COMPLIANCE_FOOTER.strip()
    if not footer:
        return base
    if footer in base:
        return base
    if not base:
        return footer
    return f"{base}\n\n{footer}"


def _is_sender_level_failure(error_type: str | None) -> bool:
    return error_type in {"auth", "throttled", "sender"}


class WorkerManager:
    """Owns one background worker thread per run."""

    def __init__(
        self,
        *,
        send_fn: Callable[..., SendResult] = send_email_smtp,
        sleep_fn: Callable[[float], None] = time.sleep,
        rand_fn: Callable[[float, float], float] = random.uniform,
    ) -> None:
        self._send_fn = send_fn
        self._sleep_fn = sleep_fn
        self._rand_fn = rand_fn
        self._lock = threading.Lock()
        self._threads: dict[int, threading.Thread] = {}
        self._stops: dict[int, threading.Event] = {}

    def is_running(self, run_id: int) -> bool:
        with self._lock:
            thread = self._threads.get(run_id)
            return bool(thread and thread.is_alive())

    def start(self, run_id: int) -> None:
        with self._lock:
            existing = self._threads.get(run_id)
            if existing and existing.is_alive():
                return
            stop_event = threading.Event()
            self._stops[run_id] = stop_event
            thread = threading.Thread(target=self._run_loop, args=(run_id, stop_event), daemon=True)
            self._threads[run_id] = thread
            thread.start()

    def stop(self, run_id: int) -> None:
        with self._lock:
            event = self._stops.get(run_id)
            if event:
                event.set()

    def _run_loop(self, run_id: int, stop_event: threading.Event) -> None:
        try:
            db.reset_sending_to_queued(run_id)
            db.refresh_run_counters(run_id)
            while not stop_event.is_set():
                run = db.get_run(run_id)
                if not run:
                    return

                status = run["status"]
                if status in {"completed", "stopped", "failed"}:
                    return
                if status == "paused":
                    self._sleep_fn(0.25 if TEST_MODE else 1.0)
                    continue
                if status != "running":
                    self._sleep_fn(0.10 if TEST_MODE else 0.25)
                    continue

                sender = db.get_sender(int(run["sender_id"]))
                if not sender or not int(sender["is_active"]):
                    db.set_run_status(run_id, "paused", "Sender is missing or inactive.")
                    db.add_audit_event(run_id, "run_paused_sender_inactive")
                    return

                ymd = datetime.now(timezone.utc).date().isoformat()
                sent_today = db.count_sender_success_today(int(sender["id"]), ymd)
                if sent_today >= int(run["daily_cap"]):
                    db.set_run_status(run_id, "stopped", f"Daily cap reached for sender on {ymd}.")
                    db.add_audit_event(run_id, "run_stopped_daily_cap", {"date": ymd, "cap": run["daily_cap"]})
                    db.refresh_run_counters(run_id)
                    return

                lead = db.claim_next_queued_lead(run_id)
                if not lead:
                    counters = db.refresh_run_counters(run_id)
                    if counters["queued_rows"] == 0 and counters["sending_rows"] == 0:
                        db.set_run_status(run_id, "completed", None)
                        db.add_audit_event(run_id, "run_completed")
                        return
                    self._sleep_fn(0.10 if TEST_MODE else 0.5)
                    continue

                lead_id = int(lead["id"])
                attempt_no = int(lead["attempt_count"]) + 1
                subject = (lead["draft_subject"] or "").strip()
                body = _append_footer(lead["draft_body"] or "")

                if len(subject) < 3 or len(body.strip()) < 3:
                    message = "Subject/body too short after validation."
                    db.insert_send_attempt(
                        run_id=run_id,
                        lead_id=lead_id,
                        sender_id=int(sender["id"]),
                        attempt_no=attempt_no,
                        status="final_fail",
                        error_type="validation",
                        error_message=message,
                    )
                    db.mark_lead_failed_final(lead_id, message)
                    db.add_audit_event(run_id, "lead_failed_validation", {"lead_id": lead_id, "message": message}, lead_id)
                    db.refresh_run_counters(run_id)
                    continue

                try:
                    smtp_password = decrypt_secret(sender["secret_token"])
                except Exception as exc:  # pragma: no cover - defensive
                    message = f"Unable to decrypt sender credentials: {exc}"
                    db.insert_send_attempt(
                        run_id=run_id,
                        lead_id=lead_id,
                        sender_id=int(sender["id"]),
                        attempt_no=attempt_no,
                        status="sender_fail",
                        error_type="auth",
                        error_message=message,
                    )
                    db.requeue_lead(lead_id, message, increment_attempt=True)
                    db.set_run_status(run_id, "paused", message)
                    db.add_audit_event(run_id, "run_paused_decrypt_failure", {"lead_id": lead_id, "message": message}, lead_id)
                    db.refresh_run_counters(run_id)
                    return

                result = self._send_fn(
                    smtp_host=sender["smtp_host"],
                    smtp_port=int(sender["smtp_port"]),
                    smtp_user=sender["smtp_user"],
                    smtp_password=smtp_password,
                    use_tls=bool(sender["use_tls"]),
                    from_name=sender["from_name"],
                    from_email=sender["from_email"],
                    to_email=lead["email"],
                    subject=subject,
                    body=body,
                )

                if result.success:
                    db.insert_send_attempt(
                        run_id=run_id,
                        lead_id=lead_id,
                        sender_id=int(sender["id"]),
                        attempt_no=attempt_no,
                        status="success",
                        smtp_response=result.smtp_response,
                    )
                    db.mark_lead_sent(lead_id)
                    db.add_audit_event(run_id, "lead_sent", {"lead_id": lead_id, "attempt_no": attempt_no}, lead_id)
                else:
                    error_type = result.error_type or "unknown"
                    error_message = result.error_message or "SMTP send failed."
                    if _is_sender_level_failure(error_type):
                        db.insert_send_attempt(
                            run_id=run_id,
                            lead_id=lead_id,
                            sender_id=int(sender["id"]),
                            attempt_no=attempt_no,
                            status="sender_fail",
                            error_type=error_type,
                            error_message=error_message,
                        )
                        db.requeue_lead(lead_id, error_message, increment_attempt=True)
                        db.set_run_status(run_id, "paused", f"Sender failure ({error_type}). {error_message}")
                        db.add_audit_event(
                            run_id,
                            "run_paused_sender_failure",
                            {"lead_id": lead_id, "error_type": error_type, "message": error_message},
                            lead_id,
                        )
                        db.refresh_run_counters(run_id)
                        return

                    if attempt_no >= MAX_RETRIES:
                        db.insert_send_attempt(
                            run_id=run_id,
                            lead_id=lead_id,
                            sender_id=int(sender["id"]),
                            attempt_no=attempt_no,
                            status="final_fail",
                            error_type=error_type,
                            error_message=error_message,
                        )
                        db.mark_lead_failed_final(lead_id, error_message)
                        db.add_audit_event(
                            run_id,
                            "lead_failed_final",
                            {"lead_id": lead_id, "attempt_no": attempt_no, "error_type": error_type},
                            lead_id,
                        )
                    else:
                        db.insert_send_attempt(
                            run_id=run_id,
                            lead_id=lead_id,
                            sender_id=int(sender["id"]),
                            attempt_no=attempt_no,
                            status="retryable_fail",
                            error_type=error_type,
                            error_message=error_message,
                        )
                        db.requeue_lead(lead_id, error_message, increment_attempt=True)
                        db.add_audit_event(
                            run_id,
                            "lead_retry_scheduled",
                            {"lead_id": lead_id, "attempt_no": attempt_no, "error_type": error_type},
                            lead_id,
                        )
                        backoff = 0.01 if TEST_MODE else RETRY_BACKOFF_BASE_SEC * (2 ** (attempt_no - 1))
                        self._sleep_fn(backoff)

                counters = db.refresh_run_counters(run_id)
                if counters["queued_rows"] == 0 and counters["sending_rows"] == 0:
                    db.set_run_status(run_id, "completed", None)
                    db.add_audit_event(run_id, "run_completed")
                    return

                run = db.get_run(run_id)
                if not run or run["status"] != "running":
                    continue
                cadence_min = float(run["cadence_min_sec"])
                cadence_max = float(run["cadence_max_sec"])
                if cadence_max < cadence_min:
                    cadence_min, cadence_max = cadence_max, cadence_min
                delay = 0.01 if TEST_MODE else self._rand_fn(cadence_min, cadence_max)
                self._sleep_fn(delay)
        except Exception as exc:  # pragma: no cover - defensive
            db.set_run_status(run_id, "failed", f"Unexpected worker crash: {exc}")
            db.add_audit_event(run_id, "run_failed_exception", {"message": str(exc)})
        finally:
            with self._lock:
                self._threads.pop(run_id, None)
                self._stops.pop(run_id, None)


worker_manager = WorkerManager()

