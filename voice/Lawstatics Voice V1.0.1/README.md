# Lawstatics Voice V1.0.0

Lawstatics Voice V1.0.0 is the first implementation of the voice-intake extension for the broader personal injury intake product. It is intentionally organized in a compact way so the important logic stays visible instead of being fragmented across dozens of files.

## What is in this version

- FastAPI backend scaffold for telephony, realtime orchestration, intake state, rules, packets, uploads, admin config, and auth
- Next.js dashboard scaffold for review and tenant configuration
- HTML architecture diagram that shows the full V1 logic flow
- Deployment and provider setup guides
- A compact automated test suite that focuses on the core orchestration logic

## Important implementation note

This repo is written so the application-owned logic is real and testable right now:

- intake state reduction
- deterministic escalation logic
- packet generation
- signed upload-link flow
- normalized provider interfaces

Third-party realtime voice wiring is deliberately isolated behind adapters. That means the codebase is ready to be connected to Twilio, OpenAI, and Google credentials without forcing you to rewrite the business logic.

## Folder layout

- `apps/api`: Python backend
- `apps/dashboard`: Next.js dashboard
- `docs/architecture`: HTML diagram and flow docs
- `docs/deployment`: deployment and runbooks
- `infra`: Docker and environment scaffolding
- `tests`: compact automated test suite
- `workers`: worker entrypoint scaffold

## Suggested first local workflow

1. Read `docs/architecture/system-diagram.html`.
2. Read `docs/deployment/provider-setup.md`.
3. Review `apps/api/prompts.py`, `apps/api/rules.py`, and `apps/api/intake.py`.
4. Configure environment variables from `.env.example`.
5. Run the backend in local mode and use the text-driven websocket flow before wiring live providers.
