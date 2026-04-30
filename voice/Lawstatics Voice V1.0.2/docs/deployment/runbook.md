# Operational Runbook

## If Twilio calls are not reaching the API

Check:
- Twilio phone number webhook settings
- public ingress URL
- TLS validity
- API logs around `/v1/telephony/twilio/inbound`

## If the live session starts but no useful packet appears

Check:
- transcript events in `/v1/calls/{call_id}/transcript`
- state patches in `/v1/calls/{call_id}/state`
- packet generation events in `/v1/calls/{call_id}/events`
- whether the caller provided enough facts to clear completeness thresholds

## If escalation feels too aggressive or too weak

Check:
- tenant escalation keywords
- severe injury keyword list
- completeness and confidence calculations in `rules.py`
- extraction quality in `intake.py`

## If upload links fail

Check:
- `SIGNING_SECRET`
- token verification behavior in `uploads.py`
- dashboard/public upload URL configuration
- object-storage credentials and bucket permissions

## If provider swapping breaks behavior

Check:
- tenant `provider_preference`
- adapter normalization in `providers.py`
- whether both providers still satisfy the same internal message contract
