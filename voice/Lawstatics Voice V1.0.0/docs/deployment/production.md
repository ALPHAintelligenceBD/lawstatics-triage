# Production Deployment Guide

## Production shape

Deploy as containerized services:
- API service
- Dashboard service
- worker service
- Postgres
- Redis
- S3-compatible object storage

## Production principles

- keep telephony routes public and stable
- keep admin auth private and hardened
- separate secrets by environment
- preserve logs and event traces
- enable backups for Postgres and object storage

## Deployment sequence

1. Provision Postgres, Redis, and object storage.
2. Apply environment variables and secrets.
3. Deploy API container.
4. Deploy dashboard container.
5. Deploy worker container.
6. Configure Twilio webhooks and media ingress.
7. Run smoke tests.
8. Place controlled real calls before opening traffic.

## Smoke tests

- `GET /health`
- login works for admin user
- config page loads tenant settings
- inbound call route returns TwiML
- websocket route accepts a local simulated session
- packet endpoint returns generated output after a test call

## Backups

At minimum:
- daily Postgres backup
- object storage backup policy for recordings/uploads
- retention policy for logs and traces

## Security follow-ups for the next version

- stronger auth and session handling
- role hardening
- provider webhook verification
- signed upload expiry and revocation list
- encryption-at-rest validation for storage layers
