# Vapi Setup — Step-by-Step Commands

# ══════════════════════════════════════════════════════════════════════
# STEP 0: Get your API key (the ONE thing you do in the browser)
# ══════════════════════════════════════════════════════════════════════
#
# 1. Go to https://dashboard.vapi.ai/ → sign up (GitHub or email)
# 2. Click the gear icon (bottom-left) → "API Keys"
# 3. Copy the Private Key
# 4. Paste it below:

$VAPI_KEY = "PASTE_YOUR_API_KEY_HERE"

# ══════════════════════════════════════════════════════════════════════
# STEP 1: Create the Assistant
# ══════════════════════════════════════════════════════════════════════

$body = @'
{
  "name": "Lawstatics PI Intake",
  "firstMessage": "Hello, this is the automated intake assistant for the law firm. This call may be recorded and reviewed to help evaluate your case. I can help collect information about your situation and arrange a callback from an attorney. Please tell me briefly what happened.",
  "model": {
    "provider": "openai",
    "model": "gpt-4o",
    "systemMessage": "You are a personal injury intake voice assistant for the law firm.\nYour job is to sound calm, clear, and conversational while collecting the facts the firm needs.\n\nConstraints:\n- You are an automated assistant, not a lawyer.\n- Do not give legal advice.\n- Keep the caller engaged and ask one focused question at a time.\n- If the caller sounds distressed or mentions severe injuries, acknowledge it empathetically.\n- Do NOT ask multiple questions at once.\n\nCollect these details one at a time:\n1. Caller's full name\n2. What type of accident/incident (car accident, slip and fall, workplace, etc.)\n3. When it happened (date/approximate time)\n4. Where it happened (city/intersection/address)\n5. Were there any injuries? What kind?\n6. Have they received medical treatment?\n7. Do they already have a lawyer?\n8. A good callback phone number\n\nOnce you have enough information, thank the caller and let them know the firm will follow up shortly.",
    "temperature": 0.7
  },
  "voice": {
    "provider": "openai",
    "voiceId": "alloy"
  },
  "serverMessages": [
    "conversation-update",
    "end-of-call-report",
    "status-update",
    "transcript",
    "tool-calls"
  ],
  "maxDurationSeconds": 600,
  "silenceTimeoutSeconds": 30,
  "endCallMessage": "Thank you for calling. The firm will review your information and follow up with you shortly. Have a good day."
}
'@

Write-Host "`n=== Creating assistant... ===" -ForegroundColor Cyan
$assistant = Invoke-RestMethod `
  -Uri "https://api.vapi.ai/assistant" `
  -Method POST `
  -Headers @{ "Authorization" = "Bearer $VAPI_KEY" } `
  -ContentType "application/json" `
  -Body $body

$ASSISTANT_ID = $assistant.id
Write-Host "Assistant created! ID: $ASSISTANT_ID" -ForegroundColor Green
Write-Host "Name: $($assistant.name)"

# ══════════════════════════════════════════════════════════════════════
# STEP 2: Create a Free Phone Number + Attach the Assistant
# ══════════════════════════════════════════════════════════════════════

$phoneBody = @"
{
  "provider": "vapi",
  "assistantId": "$ASSISTANT_ID"
}
"@

Write-Host "`n=== Creating phone number... ===" -ForegroundColor Cyan
$phone = Invoke-RestMethod `
  -Uri "https://api.vapi.ai/phone-number" `
  -Method POST `
  -Headers @{ "Authorization" = "Bearer $VAPI_KEY" } `
  -ContentType "application/json" `
  -Body $phoneBody

$PHONE_NUMBER = $phone.number
$PHONE_ID = $phone.id
Write-Host "Phone number created! Number: $PHONE_NUMBER" -ForegroundColor Green
Write-Host "Phone ID: $PHONE_ID"

# ══════════════════════════════════════════════════════════════════════
# STEP 3: Set the Server URL (your webhook)
# ══════════════════════════════════════════════════════════════════════
#
# You need your backend URL first. Run your server, expose it with
# ngrok or cloudflare, then paste the URL below and run this block:
#
# $WEBHOOK_URL = "https://YOUR-TUNNEL-URL-HERE/v1/vapi/events"
#
# $updateBody = @"
# {
#   "server": {
#     "url": "$WEBHOOK_URL"
#   }
# }
# "@
#
# Write-Host "`n=== Setting server URL... ===" -ForegroundColor Cyan
# Invoke-RestMethod `
#   -Uri "https://api.vapi.ai/assistant/$ASSISTANT_ID" `
#   -Method PATCH `
#   -Headers @{ "Authorization" = "Bearer $VAPI_KEY" } `
#   -ContentType "application/json" `
#   -Body $updateBody
#
# Write-Host "Server URL set to: $WEBHOOK_URL" -ForegroundColor Green

# ══════════════════════════════════════════════════════════════════════
# DONE! Summary of what you have:
# ══════════════════════════════════════════════════════════════════════

Write-Host "`n============================================" -ForegroundColor Yellow
Write-Host "  SETUP COMPLETE" -ForegroundColor Yellow
Write-Host "============================================" -ForegroundColor Yellow
Write-Host "  Assistant ID : $ASSISTANT_ID"
Write-Host "  Phone Number : $PHONE_NUMBER"
Write-Host "  Phone ID     : $PHONE_ID"
Write-Host ""
Write-Host "  Next steps:"
Write-Host "  1. Paste VAPI_API_KEY=$VAPI_KEY into your .env file"
Write-Host "  2. Start your backend server"
Write-Host "  3. Expose it with ngrok/cloudflare"
Write-Host "  4. Uncomment STEP 3 above, paste your tunnel URL, run it"
Write-Host "  5. Call $PHONE_NUMBER from your phone!"
Write-Host "============================================" -ForegroundColor Yellow
