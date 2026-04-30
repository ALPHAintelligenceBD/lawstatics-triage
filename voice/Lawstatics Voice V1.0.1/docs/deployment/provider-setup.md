# Provider Setup

## 1. Twilio

You need Twilio in V1 because it is the PSTN ingress provider.

Twilio is responsible for:
- owning the public phone number
- receiving inbound calls from the phone network
- invoking your backend webhooks
- opening the live media stream
- optionally storing recordings
- sending follow-up SMS for upload links

### Twilio setup checklist

1. Create a Twilio account and enable billing.
2. Buy a phone number with both Voice and SMS enabled.
3. Store these credentials:
   - `TWILIO_ACCOUNT_SID`
   - `TWILIO_AUTH_TOKEN`
   - `TWILIO_API_KEY`
   - `TWILIO_API_SECRET`
   - `TWILIO_VOICE_NUMBER`
4. Point the inbound voice webhook to:
   - `POST {API_BASE_URL}/v1/telephony/twilio/inbound`
5. Point the status callback to:
   - `POST {API_BASE_URL}/v1/telephony/twilio/status`
6. Enable media streaming in the call flow.
7. If using recordings, configure call recording in Twilio and map recording callbacks later.
8. If using SMS document links, confirm the number can send SMS in your region.

## 2. OpenAI

OpenAI is one of the two supported live voice providers in V1.

Required values:
- `OPENAI_API_KEY`
- `OPENAI_REALTIME_MODEL`

Use OpenAI when:
- the tenant provider preference is `openai`
- you want to test the OpenAI live voice path

## 3. Google

Google is the second supported live voice provider in V1.

Required values:
- `GOOGLE_API_KEY`
- `GOOGLE_REALTIME_MODEL`

Use Google when:
- the tenant provider preference is `google`
- you want a swappable alternative for rate limits, cost, or quality comparisons

## 4. Postgres

Production target store for:
- tenant records
- call sessions
- event logs
- transcripts
- packets
- upload metadata

Required value:
- `DATABASE_URL`

## 5. Redis

Production target runtime store for:
- background jobs
- retry handling
- transient session coordination

Required value:
- `REDIS_URL`

## 6. Object storage

Use S3-compatible storage for:
- recordings
- uploaded documents
- future artifacts such as packet exports

Required values:
- `OBJECT_STORAGE_ENDPOINT`
- `OBJECT_STORAGE_BUCKET`
- `OBJECT_STORAGE_ACCESS_KEY`
- `OBJECT_STORAGE_SECRET_KEY`
