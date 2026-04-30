# Outreach Wizard — Deployment Guide

## Where Things Live

```
outreach-wizard/
├── data/
│   └── outreach.db      ← THE single database. All state lives here.
├── static/              ← Frontend UI (served by FastAPI)
│   ├── index.html       ← Split-screen HTML layout
│   ├── style.css        ← Dark mode design system
│   └── app.js           ← Frontend logic + keyboard shortcuts
├── tests/               ← E2E test suite
│   └── test_e2e.py
├── .env                 ← Your secrets (never commit this)
├── .env.example         ← Template (safe to commit)
├── app.py               ← FastAPI backend (API endpoints)
├── db.py                ← Database layer (all SQL lives here)
├── email_sender.py      ← SMTP abstraction (handles sending)
├── config.py            ← Config loader (reads .env)
└── requirements.txt     ← Python dependencies
```

---

## Local Setup (Windows)

### Step 1 — Install Python 3.11+
Download from https://python.org. Check "Add to PATH" during install.

### Step 2 — Install dependencies
```powershell
cd C:\Users\User\Desktop\outreach-wizard
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Step 3 — Configure
```powershell
copy .env.example .env
notepad .env
```
Fill in your SMTP credentials and company details.

### Step 4 — Run tests
```powershell
pytest tests/ -v
```
All tests must pass before your first real send session.

### Step 5 — Start the app
```powershell
uvicorn app:app --reload
```
Open: http://localhost:8000

---

## SMTP Setup

### Gmail
1. Enable 2FA on your Google account
2. Go to: Google Account → Security → App Passwords
3. Generate a new App Password for "Mail"
4. In `.env`:
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx
FROM_EMAIL=yourname@gmail.com
```

### Outlook / Microsoft 365
```env
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=yourname@yourdomain.com
SMTP_PASSWORD=your_password
```

---

## Database

**Default location:** `data/outreach.db` (auto-created on first run)

**Change it:** Set `DB_PATH` in `.env`:
```env
DB_PATH=C:\path\to\your\outreach.db
```

### Backup
```powershell
copy data\outreach.db data\outreach_backup_%date:~-4,4%%date:~-7,2%%date:~-10,2%.db
```

> ⚠ Never put outreach.db in a public repo. It contains contact info and email content.

---

## Workflow Reminder

```
1. Codex terminal:  paste Stage 1 prompt + CSV path  →  outreach.db populated
2. Opus terminal:   paste Stage 2 prompt             →  outreach.db validated
3. Review sample:   open outreach.db in Excel/DB Browser to verify 20 rows
4. Launch app:      uvicorn app:app --reload
5. Send session:    http://localhost:8000  →  Enter to send, S to skip
6. Skip revisit:    paste skip-revisit prompt into Codex/Opus  →  re-queue
7. Export:          click ↓ Export in header bar for CSV audit trail
```
