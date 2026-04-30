# SMTP Integration Plan (No Implementation in This Task)

This document is a rollout plan for live SMTP operations. It is intentionally non-implementation guidance.

## Current State
- Send API exists.
- Global send safety switch exists and defaults to OFF.
- Pre-send stop-loss checks exist (minimum subject/body length).
- Safety gate blocks are logged and exportable.

## Goal
Enable controlled live sending when you are ready, without changing operator workflow.

## Rollout Steps
1. Credential Setup
- Fill `.env` with SMTP host, port, username, password, from-name, from-email.
- Use provider app-passwords where applicable.

2. Dry Validation Session
- Keep send switch OFF.
- Load a small reviewed dataset.
- Confirm queue, stats, manual-review counts, and safety-block export behavior.

3. Controlled Live Session
- Toggle send switch ON from UI.
- Start with a very small batch and monitor provider response.
- Keep provider throttling limits conservative.

4. Post-Session Audit
- Export sent log CSV.
- Export safety-block log CSV.
- Review failures and move manual-review leads back through reviewer flow.

## Operational Safeguards
- Keep send switch OFF by default between sessions.
- Never bypass stop-loss checks.
- Treat manual-review queue as blocked until explicitly reviewed.

## Suggested Future Enhancements (Optional)
- Add provider-specific retry/backoff policy.
- Add bounce/complaint ingestion.
- Add per-campaign metadata for audit exports.
