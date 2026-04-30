# Outreach Wizard V2.0.0

Local Stage-3 send console for verified personal-injury outreach campaigns.

## What This App Does
- Imports Stage-2 verified CSV output (`review_status=pass|fail`).
- Applies strict schema checks and blocks malformed rows.
- Queues only `review_status=pass` rows for send.
- Sends emails one-by-one with jittered pacing (default 15-30s).
- Enforces per-sender daily cap (default 50/day).
- Logs attempts, failures, and audit events in SQLite.
- Exports run results as CSV.

## What This App Does Not Do
- It does not run Stage 1 enrichment or Stage 2 verification itself.
- It does not expose internet-facing user authentication (local app usage only).

## Quick Start
```powershell
cd C:\Users\User\Desktop\outreach-wizard\outreach-wizard-v2.0.0
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn owv2.api:app --reload
```

Open: `http://localhost:8000`

## Full Guide
See `DEPLOYMENT_GUIDE.md` for complete setup, team operations, E2E testing, and troubleshooting.

