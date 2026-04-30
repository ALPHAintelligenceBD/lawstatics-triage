# Logic Flow

## Inbound call flow

1. Caller dials the firm's Twilio number.
2. Twilio sends a webhook to `POST /v1/telephony/twilio/inbound`.
3. The backend resolves the tenant, creates a call session, logs `call.started`, and returns TwiML.
4. Twilio opens a stream to `WS /v1/realtime/calls/{call_id}/media`.
5. The realtime module loads tenant config and provider preference.
6. The provider adapter drives the conversation, while the app independently:
   - stores transcript segments
   - updates structured state
   - evaluates escalation and completeness rules
   - logs all relevant events
7. On end-of-call, `jobs.py` generates the packet.
8. Dashboard users review the packet, transcript, state, uploads, and event history.

## Upload flow

1. Staff or system requests documents via `POST /v1/calls/{call_id}/request-documents`.
2. The backend signs a one-time token and records a document request.
3. Twilio SMS sends the caller a link.
4. The upload completion endpoint records the uploaded file metadata.
5. The uploaded document appears as part of the call review surface.

## Swap points

- `providers.py`: switch OpenAI and Google, or replace the live lane later.
- `db.py`: replace in-memory repository with Postgres-backed persistence.
- `jobs.py`: replace inline runner with Redis-backed workers.
- `uploads.py`: replace placeholder storage completion with real S3 multipart flow.
