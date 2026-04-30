# Outreach Wizard V2.0.0 - Deployment and Operations Guide

This guide is written for a local team workflow (your machine/LAN), not public internet hosting.

---

## 1. Purpose and Scope

Outreach Wizard V2.0.0 is the **Stage 3** sender in your 3-stage outreach pipeline:

1. Stage 1 (Codex CLI): enrich lead context + draft email.
2. Stage 2 (Opus CLI): verify context and draft quality.
3. Stage 3 (this app): import verified CSV, gate by verifier status, send safely, and audit.

This app is optimized for:
- Personal injury law outreach.
- Small-to-mid batch runs (for example 20-200 leads per run).
- Multi-sender profile support, one sender selected per campaign run.
- Controlled pacing and anti-spam safeguards.

---

## 2. Folder Layout (Neatly Organized)

```text
outreach-wizard-v2.0.0/
├── .env.example
├── README.md
├── DEPLOYMENT_GUIDE.md
├── requirements.txt
├── data/
│   └── .gitkeep
├── owv2/
│   ├── __init__.py
│   ├── api.py              # FastAPI routes and CSV import contract
│   ├── config.py           # Environment-based runtime settings
│   ├── db.py               # SQLite schema + persistence functions
│   ├── orchestrator.py     # Background send worker logic
│   ├── security.py         # Secret encryption (DPAPI on Windows)
│   └── smtp_client.py      # SMTP send + connection test abstraction
├── scripts/
│   └── smtp_smoke_live.py  # Optional live SMTP smoke test helper
├── static/
│   ├── index.html          # Local dashboard UI
│   ├── style.css
│   └── app.js
├── templates/
│   ├── stage1_codex_prompt.md
│   └── stage2_opus_prompt.md
├── samples/
│   └── stage2_verified_sample.csv
└── tests/
    └── test_v2_e2e.py      # End-to-end and workflow tests
```

---

## 3. Prerequisites

### Required
- Windows 10/11 (recommended in your environment).
- Python 3.11+.
- SMTP-enabled mailbox credentials (app password recommended).

### Optional but Recommended
- Separate sender mailbox per campaign type.
- Test inbox for live smoke validation before first production run.

---

## 4. Installation (Windows)

From `C:\Users\User\Desktop\outreach-wizard\outreach-wizard-v2.0.0`:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and keep defaults unless you intentionally need to change them.

---

## 5. Configuration Reference

`.env` keys:

- `V2_DB_PATH`
  - SQLite file path.
  - Default: `data/outreach_v2.db`.

- `V2_MAX_RETRIES`
  - Max attempts per lead before final fail.
  - Default: `3`.

- `V2_RETRY_BACKOFF_BASE_SEC`
  - Retry base delay (`base * 2^(attempt-1)`).
  - Default: `2`.

- `V2_DEFAULT_CADENCE_MIN_SEC` / `V2_DEFAULT_CADENCE_MAX_SEC`
  - Send interval range for new runs.
  - Default: `15` and `30`.

- `V2_DEFAULT_DAILY_CAP`
  - Daily successful sends allowed per sender mailbox.
  - Default: `50`.

- `V2_COMPLIANCE_FOOTER`
  - Appends to every outbound email.
  - Keep this enabled for compliance hygiene.

- `V2_TEST_MODE`
  - Set `true` only for testing (short waits).

---

## 6. Running the App

```powershell
uvicorn owv2.api:app --reload
```

Open:
- Dashboard: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`

---

## 7. Sender Authentication (SMTP)

You asked specifically about endpoint authentication: for sending, V2 authenticates each mailbox via SMTP credentials.

### Recommended Auth Method
- Use **app passwords** for each sender mailbox.
- Create one sender profile per mailbox in dashboard section "Sender Profiles".

### Gmail / Google Workspace
1. Enable 2FA on sender account.
2. Generate App Password.
3. Sender config:
   - Host: `smtp.gmail.com`
   - Port: `587`
   - TLS: enabled
   - SMTP User: full email
   - SMTP Password: app password

### Microsoft 365 / Outlook
1. Confirm SMTP AUTH allowed for mailbox.
2. Use app password if policy requires.
3. Sender config:
   - Host: `smtp.office365.com`
   - Port: `587`
   - TLS: enabled

### Secret Storage
- V2 encrypts passwords using DPAPI on Windows (`owv2/security.py`).
- Secrets are tied to the machine/user context.

---

## 8. Stage Handoff Contract (Strict)

V2 imports **Stage 2 output CSV** only.

Required columns:
- `first_name`
- `email`
- `context_bundle`
- `draft_subject`
- `draft_body`
- `review_status`
- `review_summary`
- `sources`

Rules:
- Missing required columns blocks import.
- Invalid email blocks row.
- `review_status` must be `pass` or `fail`.
- Only `pass` rows become send-queued.
- `fail` rows are kept in run history but blocked from send.

---

## 9. Daily Operator Workflow

### Step A - Setup Sender
1. Open dashboard.
2. Add sender profile.
3. Click "Test SMTP" to verify auth.

### Step B - Import Stage 2 CSV
1. Choose sender.
2. Set cadence and daily cap (or keep defaults).
3. Upload verified CSV.
4. Note generated `Run ID`.

### Step C - Validation and Confirmation
1. Enter `Run ID`.
2. Click `Validation` and inspect blocked rows.
3. Click `Confirm Batch` when acceptable.

### Step D - Start Sending
1. Click `Start`.
2. Monitor with `Status` and `Attempts`.
3. Use `Pause`/`Resume` as needed.
4. Use `Stop` to end run manually.

### Step E - Export and Archive
1. Click `Export CSV`.
2. Store export in your campaign archive folder.

---

## 10. Safety and Delivery Controls

Built-in protections:
- Strict `review_status=pass` gate.
- One-by-one sends, no burst mode.
- Jittered cadence (default 15-30s).
- Per-sender daily cap (default 50/day).
- Retry with backoff for transient lead-level failures.
- Pause whole run on sender-level auth/throttle failures.
- Mandatory confirmation step before production sends.

---

## 11. Testing and Verification

### 11.1 Automated E2E
Run:
```powershell
pytest -q
```

Coverage includes:
- CSV schema validation and gating behavior.
- Run lifecycle (confirm/start/pause/resume/stop).
- Retry/failure handling.
- Export endpoint behavior.

### 11.2 Live SMTP Smoke (Recommended Before Team Rollout)
Use the helper script:
```powershell
python scripts\smtp_smoke_live.py `
  --host smtp.gmail.com `
  --port 587 `
  --user your_sender@domain.com `
  --password "app-password" `
  --from-name "Your Name" `
  --from-email your_sender@domain.com `
  --to-email your_test_inbox@domain.com
```

Confirm:
- Email arrives.
- From identity is correct.
- Footer present.
- No auth/throttle errors.

---

## 12. Backup and Recovery

### Backup
Database file:
- Default: `data/outreach_v2.db`

Backup command:
```powershell
copy data\outreach_v2.db data\outreach_v2_backup_%date:~-4,4%%date:~-7,2%%date:~-10,2%.db
```

### Recovery
1. Stop app.
2. Replace `data/outreach_v2.db` with backup copy.
3. Start app again.

---

## 13. Operational Troubleshooting

### "Sender test fails: auth"
- Check SMTP user/password.
- Recreate app password.
- Confirm account 2FA and SMTP policy.

### "Run paused due to sender failure"
- Usually auth or provider throttle.
- Validate sender health with test endpoint.
- Resume after correction.

### "Import blocked: missing columns"
- Ensure Stage 2 CSV includes exact required headers.

### "No queued rows after import"
- All rows are `fail` or blocked by schema.
- Review validation report and Stage 2 verifier output.

### "Run stopped at daily cap"
- Intended behavior.
- Resume next day or increase cap explicitly for future runs.

---

## 14. Local Security Guidance

For local team usage, do at minimum:
- Keep machine user account protected.
- Restrict folder access to authorized operators.
- Never commit `.env` or DB files to public repos.
- Rotate app passwords periodically.
- Keep `V2_COMPLIANCE_FOOTER` enabled.

---

## 15. Production-Readiness Checklist (Local Team)

Before first team session:
- [ ] Sender profiles created and SMTP tested.
- [ ] `.env` reviewed and defaults confirmed.
- [ ] `pytest -q` passes.
- [ ] Live smoke test passed.
- [ ] Backup plan tested.
- [ ] Operators know run control workflow.

Per campaign:
- [ ] Stage 2 CSV validated.
- [ ] Run confirmed by operator.
- [ ] Monitor attempts during send.
- [ ] Export archived post-run.

---

## 16. Upgrade Notes

This is a fresh V2 line (`2.0.0`) and does not require importing v1 state.

If you later need migration utilities:
- Add an explicit migration script under `scripts/`.
- Keep a copy of both DB files before attempting migration.

---

## 17. Command Reference

Setup:
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Run app:
```powershell
uvicorn owv2.api:app --reload
```

Run tests:
```powershell
pytest -q
```

---

## 18. Support Handoff Notes for Team Members

If a teammate takes over operations, share:
- This guide.
- Sender mailbox ownership list.
- Current cadence/cap policy.
- Backup location and rotation frequency.
- Last known good smoke-test date.
