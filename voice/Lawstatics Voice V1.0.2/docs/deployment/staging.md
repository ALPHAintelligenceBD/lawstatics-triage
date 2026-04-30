# Staging Deployment Guide

## Objective

Staging should behave like production but use test phone numbers, non-production provider keys, and clearly labeled data.

## Recommended staging components

- API container
- Dashboard container
- Postgres
- Redis
- S3-compatible storage
- tunnel or public ingress for Twilio callbacks

## Staging checklist

1. Create a dedicated staging Twilio number.
2. Use separate OpenAI/Google keys if possible.
3. Set `ENVIRONMENT=staging`.
4. Point Twilio webhooks to the staging API URL.
5. Enable detailed logs and preserve transcripts/events.
6. Run scripted test calls before every release.
7. Verify dashboard reads the correct staging API base URL.

## Release gate

Do not promote changes until you verify:
- inbound calls create sessions
- state updates from transcripts
- escalation rules behave as expected
- packet generation completes
- upload links are signed correctly
- provider preference switches do not break flow
