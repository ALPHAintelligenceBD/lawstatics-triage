# Local Development Guide

## Goal

Run the backend, dashboard, and supporting services locally so you can inspect the full product shape before wiring every provider feature.

## Prerequisites

- Python 3.11+
- Node.js 20+
- Docker Desktop
- Twilio account if you want real inbound calls

## 1. Configure environment

1. Copy `.env.example` to `.env`.
2. Fill in at least:
   - `SIGNING_SECRET`
   - `TWILIO_VOICE_NUMBER`
   - demo admin email/password
3. Add provider keys later when you are ready to wire OpenAI/Google.

## 2. Start infrastructure

From `infra`, start the container stack.

Services included:
- Postgres
- Redis
- MinIO as S3-compatible storage

## 3. Run the API

Suggested command:

```powershell
uvicorn api.main:app --reload --app-dir apps
```

## 4. Run the dashboard

Suggested command:

```powershell
cd apps/dashboard
npm install
npm run dev
```

## 5. Optional: expose local API to Twilio

Use a tunnel such as ngrok or Cloudflare Tunnel.

You need public URLs for:
- `/v1/telephony/twilio/inbound`
- `/v1/telephony/twilio/status`
- `/v1/realtime/calls/{call_id}/media`

## 6. First test path

Even before connecting live provider audio, you can:
- create a call through the inbound route
- connect to the websocket manually
- send `caller_text` messages as JSON
- inspect packet/state/transcript generation
- review the output in the dashboard

That gives you a fast local loop for editing prompts, rules, and state extraction.
