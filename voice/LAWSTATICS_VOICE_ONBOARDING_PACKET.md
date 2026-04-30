# Privacce Labs LLC — Lawstatics Voice Onboarding Packet

If you're reading this, the point is simple: I want you to get up to speed fast enough that your input is useful, not polite. I do not need generic commentary. I need you to understand what we're building, why the architecture looks the way it does, where the current implementation is strong, where it is weak, and where to start pulling on the right threads.

This work sits under Privacce Labs LLC, registered in Wyoming. The product brand is Lawstatics, and the public domain is `lawstatics.com`.

This project is not a generic chatbot and it is not a generic voice bot. It is the Lawstatics voice-intake system for personal injury law firms, and voice is one channel inside that broader intake product.

I am giving you this packet so that when we sit together, we can discuss architecture, tradeoffs, failure modes, scoring, routing, and next implementation steps without spending the first hour re-explaining background.

## 1. What we are building

At the highest level, Lawstatics is a personal injury intake and lead-handling system being built under Privacce Labs LLC for plaintiff-side law firms.

The broader Lawstatics product direction is:
- capture inbound leads
- qualify and triage them
- gather structured facts
- decide what needs fast attention and what can wait
- produce an internal lawyer/staff packet that makes review faster

Voice is one intake channel inside that system.

That means the voice system is supposed to do more than just talk.

It needs to:
- answer naturally
- keep callers engaged
- gather useful case facts
- probe for missing information
- notice urgency
- feed structured state into the rest of the product
- produce an internal information packet

The real output is not the conversation itself. The real output is the structured intake state plus the internal packet.

## 2. Why voice matters here

Personal injury callers are messy in a very specific way.

They may be:
- emotional
- rambling
- incomplete
- unsure about dates and details
- unsure what is legally relevant
- urgent in ways that need escalation

A form is good for clean data collection.
A voice system is better when the caller is overwhelmed, impatient, upset, or simply more comfortable speaking than typing.

So the point of the Lawstatics voice system is:
- capture more signal before a human gets involved
- keep the caller from dropping off
- collect enough information for better routing
- reduce the time staff spend on low-value repeated intake work

## 3. What matters most in this product

The things that matter most in Lawstatics are not flashy autonomy.

What matters is:
- caller experience
- natural probing
- structured fact capture
- routing and urgency handling
- clean observability
- lawyer-ready output

That is why I care about speech-to-speech. It feels better on live calls. But that choice also creates auditability problems, so the rest of the Lawstatics application has to stay very explicit and structured.

## 4. Core terms you need to know

### ASR
Automatic Speech Recognition. Audio in, text out.

### TTS
Text-to-Speech. Text in, audio out.

### S2S
Speech-to-speech. The model handles audio input and audio output directly in a realtime loop.

### VAD
Voice Activity Detection. The system decides when a person has started or stopped speaking.

### Barge-in
Interruption handling. If the user starts speaking while the assistant is speaking, the system needs to detect that and react cleanly.

### Context window
How much context the model can keep active in the current session.

### Structured extraction
Turning messy human speech into explicit fields like incident type, injury status, treatment status, callback preference, urgency, and next action.

### Packet
The internal summary that staff or lawyers review after or during intake.

### Agentic system
A system that does not just answer. It can decide actions and move a task forward end to end within defined boundaries.

## 5. Voice systems by generation

This matters because if you do not understand the generation shift, you will miss why the architecture looks the way it does.

### Generation 1: classic speech automation
This is the older bank/support/phone-tree world.

Typical stack:
- keypad or DTMF menus
- rigid IVR trees
- grammar-based or keyword-based speech recognition
- intent classification by rules or constrained matching
- workflow engine decides the branch

This is what people mean when they talk about old-school automated phone systems.

What it was good at:
- deterministic routing
- compliance
- predictable behavior
- easy auditability
- simple support flows

What it was bad at:
- weak natural language understanding
- terrible probing
- brittle handling of messy speech
- robotic feel
- poor interruption handling

Why it still matters:
- it teaches you the value of explicit control
- it is still useful in high-compliance or narrow-routing environments
- it reminds you that predictability is not optional in business-critical systems

### Generation 2: ASR -> LLM -> TTS
This is the modern modular voice stack most people first build.

Typical flow:
- audio comes in
- ASR turns it into text
- LLM reasons over the text
- TTS speaks the reply

Why this became popular:
- much more flexible than classic IVR
- easy to inspect intermediate text
- easier to log and debug
- easier to swap components

What it is good at:
- observability
- modular debugging
- structured extraction
- tool use and business logic around the LLM
- easier audits and transcripts

What it is bad at:
- serial latency adds up
- interruptions feel worse
- turn-taking can feel robotic
- emotional cadence is weaker

This is the architecture I would choose first if auditability was the top concern.

### Generation 3: realtime speech-to-speech
This is the frontier direction for low-latency voice systems.

Typical flow:
- audio goes into a realtime model
- the model reasons in a live multimodal session
- audio comes back out directly
- transcripts and structured state are handled in parallel by the application

Why this matters:
- lower latency
- better interruption handling
- more natural feel
- less “please wait while I think” behavior
- better emotional and conversational rhythm

What it is good at:
- human feel
- live probing
- barge-in handling
- caller engagement

What it is bad at:
- harder to inspect intermediate reasoning
- easier to lose visibility if you let the model own too much
- more difficult debugging if the rest of the system is weak

That last line is the entire architectural lesson here.

If you use S2S, the application around it has to become more disciplined, not less.

## 6. Transformers, but only the part you actually need

You do not need a research-level understanding of transformers to work on this system, but you do need a working mental model.

A transformer is the family of architecture behind modern large language models and a lot of modern multimodal models.

What matters in practice:
- the model processes sequences of tokens
- attention lets it weigh which earlier parts of the sequence matter for the current step
- with enough scale and training, it becomes good at language, reasoning, instruction following, and pattern completion
- newer models extend that to audio, image, video, and tool use

What matters here specifically:
- the model is not “thinking like a human”
- it is mapping context to likely useful next outputs under constraints
- performance depends heavily on prompting, session setup, turn management, and what external state you give it
- if you want reliability, you must decide what stays inside the model and what stays outside it

For this product, that means:
- the model can handle the live conversational front end
- the application should own business logic, routing, state, scoring, persistence, and packet generation

## 7. What agentic systems mean here

A lot of people use the word “agent” too loosely. I do not mean “the model said two things and called a function once.”

What I mean by agentic system here is a system that can:
- gather information
- update its own working state
- decide what needs to happen next
- move the task toward completion

That does not mean full autonomy.

In legal-intake systems, broad autonomy is usually a bad idea early on, and that applies directly to how I want Lawstatics to evolve.

The first agentic behavior I care about here is narrow and useful:
- keep the intake moving
- figure out whether important information is missing
- estimate urgency/completeness/confidence
- decide whether to continue intake, flag urgency, or prepare the packet for review

So the first agentic task is basically this:
- caller speaks
- system gathers facts
- system updates structured state
- system applies explicit rules and thresholds
- system decides next action
- system produces packet

That is enough agency for V1 thinking.

I do not want a fake autonomous lawyer.
I want a constrained intake system that makes useful decisions inside hard boundaries.

## 8. The current architecture in plain English

The current Lawstatics voice system has two lanes.

### Live lane
This is the actual conversation path.

Main idea:
- Twilio brings in the call
- Twilio streams audio to our backend over a websocket media stream
- the backend relays that audio to a realtime model
- the model sends audio back
- Twilio plays that audio to the caller

Right now, the live lane is wired around OpenAI Realtime in the active path.

### Parallel structured lane
This exists because the live lane alone is not enough.

Main idea:
- transcripts are captured as the call progresses
- structured intake state is updated outside the model
- rules evaluate urgency, completeness, and confidence
- packet generation happens outside the model
- staff can review what happened afterward

This is the part that makes Lawstatics usable for a law firm instead of just sounding impressive in a demo.

### Why the architecture is shaped this way
Because the core tradeoff is this:
- S2S gives better live interaction
- modular structured processing gives better control and observability

So the design principle is:
- model owns the live conversational front end
- application owns the product logic

## 9. Current repo map

The active voice work lives in `Lawstatics Voice V1.0.0`, which is the current implementation branch of the Lawstatics voice channel under Privacce Labs LLC.

### Root-level things that matter
- `browser_phone.html`
  - browser-based softphone for manual audio testing using the Twilio Voice JavaScript SDK
- `.env.example`
  - baseline configuration surface
- `README.md`
  - quick summary of what this version is

### `apps/api`
This is the backend for the current Lawstatics voice system.

Key modules:
- `main.py`
  - FastAPI app bootstrap, CORS, route registration, and read endpoints for calls/state/packets
- `telephony.py`
  - Twilio webhooks and Twilio client token generation
- `realtime.py`
  - active live audio relay between Twilio Media Streams and OpenAI Realtime
- `intake.py`
  - transcript-to-structured-state extraction logic
- `rules.py`
  - deterministic urgency/completeness/confidence logic
- `packets.py`
  - internal packet generation
- `db.py`
  - in-memory repository surface for calls, events, transcripts, packets, and config
- `auth.py`
  - simple auth for internal dashboard use
- `admin.py`
  - tenant config, rules, and question-policy endpoints
- `uploads.py`
  - document request and upload metadata flow
- `prompts.py`
  - system prompt and greeting/disclosure text
- `providers.py`
  - provider-abstraction idea still exists here, but the current live audio path is not using it as the main execution path anymore

### `apps/dashboard`
This is the internal review/config surface for Lawstatics staff and future firm operators.

Current purpose:
- view call queue
- inspect call state and packet
- inspect tenant config
- map frontend pages to backend endpoints

### `docs/architecture`
Current diagrams and logic flow.

### `docs/deployment`
Provider setup, local/staging/production notes, and runbook material.

### `tests`
Compact automated tests for the current app-owned logic.

### `workers`
Worker entrypoint scaffold. The current implementation still leans on inline/background-lite behavior rather than a real Redis-backed production worker setup.

## 10. Important current architectural drift

This matters for auditing.

The repo still contains a provider-abstraction module (`providers.py`) that reflects the intended long-term design.

But the active realtime path in `realtime.py` is now directly wired to OpenAI Realtime over websocket.

That means there is a real difference between:
- intended architecture
- current active implementation

That is exactly the kind of thing I want useful eyes on.

The current state is:
- OpenAI live path: partially wired in active realtime flow
- Google live path: not yet the active live path
- provider abstraction: still present, but not what the current live audio route actually uses

## 11. Endpoint catalog

This section matters because I want you to understand Lawstatics as a working software system, not just as folders.

## Health and call review endpoints

### `GET /health`
Who calls it:
- developers, scripts, deployment checks

Input:
- none

Output:
- simple health JSON with app name and environment

Why it exists:
- fastest sanity check that the backend is alive

### `GET /v1/calls`
Who calls it:
- dashboard call queue
- anyone inspecting current call sessions

Input:
- none

Output:
- list of known calls with their current state snapshot

Why it exists:
- primary review surface for what sessions currently exist

### `GET /v1/calls/{call_id}`
Who calls it:
- call detail view

Input:
- call id in path

Output:
- one call session with current structured state

Why it exists:
- main object-level inspection endpoint

### `GET /v1/calls/{call_id}/events`
Who calls it:
- audit/debug workflows

Input:
- call id in path

Output:
- event timeline for that call

Why it exists:
- this is the main audit trail for what the system thought happened

### `GET /v1/calls/{call_id}/transcript`
Who calls it:
- review/debug workflows

Input:
- call id

Output:
- transcript segments for caller and assistant

Why it exists:
- transcript inspection, debugging, and packet verification

### `GET /v1/calls/{call_id}/state`
Who calls it:
- debugging and review workflows

Input:
- call id

Output:
- current structured intake state

Why it exists:
- lets you inspect what the application currently believes about the case

### `GET /v1/calls/{call_id}/packet`
Who calls it:
- call detail review UI
- internal packet inspection

Input:
- call id

Output:
- the generated internal decision packet

Why it exists:
- this is the staff/lawyer-facing output of the intake system

## Auth endpoints

### `POST /v1/auth/login`
Who calls it:
- internal dashboard login flow

Input:
- email and password

Output:
- bearer token

Why it exists:
- gives internal users access to the dashboard/API

### `POST /v1/auth/logout`
Who calls it:
- dashboard session flow

Input:
- none

Output:
- simple ok response

Why it exists:
- placeholder logout surface

### `GET /v1/auth/me`
Who calls it:
- dashboard session validation

Input:
- bearer token in `Authorization`

Output:
- current user object

Why it exists:
- tells the UI who is signed in

## Twilio telephony endpoints

### `POST /v1/telephony/twilio/inbound`
Who calls it:
- Twilio when a phone call comes into the Twilio number

Input:
- form data such as `From`, `To`, and `CallSid`

Output:
- TwiML that tells Twilio how to continue the call
- currently returns a `<Connect><Stream>` response so audio is streamed to the backend websocket

Side effects:
- creates the call session
- logs initial events

Why it exists:
- this is the real PSTN ingress entrypoint

### `POST /v1/telephony/twilio/status`
Who calls it:
- Twilio call status callbacks

Input:
- form data such as `CallSid` and `CallStatus`

Output:
- confirmation JSON with current mapped status

Side effects:
- updates call status
- logs end-of-call event when appropriate

Why it exists:
- tracks lifecycle changes coming back from Twilio

### `POST /v1/telephony/twilio/token`
Who calls it:
- `browser_phone.html`
- any browser softphone or Twilio Client JS flow

Input:
- none right now

Output:
- Twilio access token JWT

Why it exists:
- this enables browser-based audio testing through the Twilio Voice JavaScript SDK

Current note:
- this path depends on a TwiML App SID in config, which means the browser-phone path has extra Twilio setup beyond the PSTN inbound flow

## Realtime endpoint

### `WS /v1/realtime/calls/{call_id}/media`
Who calls it:
- Twilio Media Streams during the call

Input:
- Twilio websocket messages such as `start`, `media`, and `stop`
- audio payloads are forwarded to OpenAI Realtime in the active path

Output:
- Twilio-compatible media messages carrying AI-generated audio back to the call

Side effects:
- logs media connection events
- updates transcripts when transcription completes
- merges transcript into structured state
- runs deterministic rules
- logs escalation when triggered
- finalizes packet at stop/end

Why it exists:
- this is the actual live conversation bridge

This endpoint is one of the most important places in the whole Lawstatics voice system.

## Upload/document endpoints

### `POST /v1/calls/{call_id}/request-documents`
Who calls it:
- staff workflow or future system-triggered follow-up flow

Input:
- call id in path

Output:
- signed upload link and document-request id

Side effects:
- logs document request and SMS-sent event

Why it exists:
- this is the first step in post-call evidence collection

### `POST /v1/uploads/session`
Who calls it:
- upload client flow

Input:
- call id, filename, channel

Output:
- token and storage key

Why it exists:
- creates the signed session for upload handling

### `POST /v1/uploads/complete`
Who calls it:
- upload completion flow

Input:
- signed token, filename, size

Output:
- uploaded document id and storage key

Why it exists:
- records that a document has been attached to the intake

Current note:
- the current flow records metadata, but it is not yet a full production object-storage pipeline

## Tenant config endpoints

### `GET /v1/tenants/{tenant_id}/config`
Who calls it:
- dashboard config page

Input:
- tenant id

Output:
- tenant config object

Why it exists:
- this is the broad configuration surface for one tenant

### `PUT /v1/tenants/{tenant_id}/config`
Who calls it:
- dashboard/admin tooling

Input:
- config patch payload

Output:
- updated config object

Why it exists:
- updates tenant-specific settings such as provider preference, disclosure text, and other behavior

### `GET /v1/tenants/{tenant_id}/rules`
### `PUT /v1/tenants/{tenant_id}/rules`
Who calls it:
- dashboard/admin flow

Input:
- tenant id and optional patch payload

Output:
- escalation/severe-injury keyword sets

Why it exists:
- keeps routing policy externally editable instead of burying it in prompts

### `GET /v1/tenants/{tenant_id}/questions`
### `PUT /v1/tenants/{tenant_id}/questions`
Who calls it:
- dashboard/admin flow

Input:
- tenant id and optional patch payload

Output:
- question policy object

Why it exists:
- this is where the firm controls which facts matter and how much

## 12. How one call is supposed to move through the system

There are currently two practical entry paths into the Lawstatics voice system.

### Path A: real PSTN inbound call
1. Person calls the Twilio phone number.
2. Twilio hits `POST /v1/telephony/twilio/inbound`.
3. Backend creates a call session and returns TwiML with `<Connect><Stream>`.
4. Twilio opens the realtime websocket.
5. Caller audio is streamed in.
6. Backend relays audio to OpenAI Realtime.
7. OpenAI sends audio back.
8. Backend sends AI audio back to Twilio.
9. Transcript completion events trigger state extraction and rule evaluation.
10. On stop/end, packet finalization runs.
11. Dashboard can inspect the call, transcript, state, and packet.

### Path B: browser test phone
1. `browser_phone.html` requests `POST /v1/telephony/twilio/token`.
2. Browser creates a Twilio `Device` with the token.
3. Browser initiates a call through Twilio Client JS.
4. Twilio uses the configured TwiML App to fetch the server-side call instructions.
5. From there the call should land in the same overall backend-controlled flow.

This browser path matters because it is part of current manual audio testing.

## 13. The older deterministic scoring system and why it still matters

The older `lawyer-client-intake` repo is important because it shows the product philosophy before voice entered the picture inside the broader Privacce Labs LLC / Lawstatics direction.

That older system used:
- deterministic scoring
- escalation categories
- memo generation
- structured intake state
- an LLM only as a supporting tool, not as the core source of truth

The older scoring rubric was explicit:
- Injury: 25 max
- Liability: 25 max
- Timeliness: 20 max
- Insurance: 15 max
- Completeness: 15 max

Buckets:
- 70-100 qualified
- 40-69 borderline
- 0-39 reject

Escalation categories included things like:
- high value
- severity
- time critical

Why this matters to the Lawstatics voice system:
- voice should not erase deterministic business logic
- voice is a better front end, not a replacement for good routing logic
- the model should help gather and structure data, but the business still needs explicit scoring/routing you can trust

### The current voice repo versus the old scoring repo
The current voice repo does not yet implement that same full older scoring rubric.

Right now it has:
- urgency
- completeness
- confidence
- next action

That is a useful start, but it is not yet the same as the older full deterministic scoring approach.

This is an important audit point.

## 14. What is implemented right now

As of the current state of the repo, the following is materially present in Lawstatics Voice V1.0.0:
- FastAPI backend
- Twilio inbound webhook
- Twilio browser-client token endpoint
- active realtime websocket relay to OpenAI Realtime
- transcript-driven state updates
- deterministic urgency/completeness/confidence evaluation
- packet generation
- internal dashboard scaffold
- document-request/upload metadata flow
- basic internal auth/config surfaces

That means this is no longer just a pure paper architecture. There is real execution flow here.

## 15. What is still incomplete or inconsistent

This is where I want good scrutiny, because this is the gap between the current Lawstatics implementation and the more robust product shape I actually want.

### Provider abstraction is not fully honored in the active path
The repo still talks about swappable providers, but the live path is directly wired to OpenAI in `realtime.py`.

### Google is not the active live path yet
The codebase still has Google-related config and provider intent, but the actual live bridge is currently OpenAI-centric.

### Persistence is still lightweight
`db.py` is still an in-memory repository, which means the system is not yet behaving like a real Postgres-backed operational service.

### Worker model is still thin
There is a worker scaffold, but not a full production queue/worker setup.

### Upload/storage flow is not production-grade yet
The current upload flow records metadata and signed tokens, but it is not yet a fully wired storage pipeline.

### Config surface and env surface are not perfectly aligned
The current config expects `TWILIO_TWIML_APP_SID`, but `.env.example` does not currently expose it.

### Status/event handling still deserves audit attention
Twilio call states and realtime media lifecycle handling are easy places for edge-case bugs and drift.

## 16. What I want you to pay attention to during audit

If you are trying to produce useful input fast inside Lawstatics, focus on these questions:

### Realtime path
- Is the Twilio audio relay into OpenAI Realtime set up cleanly?
- Are the chosen audio formats and session config sensible?
- Is interruption handling good enough?
- Is the split between live lane and application-owned logic actually preserved?

### State and routing
- Does transcript extraction capture the right facts?
- Are urgency/completeness/confidence the right early signals?
- Where should the older deterministic scoring system be pulled back in?
- Which routing decisions should remain rule-based no matter what?

### Architecture drift
- Where is the intended architecture diverging from the current implementation?
- Is the provider abstraction real or mostly aspirational right now?
- Are we accidentally centralizing too much in the live voice path?

### Operability
- What can be debugged cleanly today?
- What would be painful to debug in production?
- What should be logged but currently is not?

## 17. Internal docs and files worth reading first

Start with these internal Lawstatics project artifacts:
- `Lawstatics Voice V1.0.0/README.md`
- `Lawstatics Voice V1.0.0/docs/architecture/logic-flow.md`
- `Lawstatics Voice V1.0.0/docs/architecture/system-diagram.html`
- `Lawstatics Voice V1.0.0/docs/deployment/provider-setup.md`
- `Lawstatics Voice V1.0.0/browser_phone.html`
- `lawyer-client-intake/DEPLOYMENT_GUIDE.md` especially the architecture and scoring sections

If you only read one old artifact from the earlier intake system, read the deployment guide from `lawyer-client-intake`. It captures the older thinking around deterministic scoring, escalation, and memo generation.

## 18. External resources I actually want you to use

These are not random links. They are here because they map directly to the Lawstatics system we are building.

### Must-read / must-watch now
- The Illustrated Transformer
  - https://jalammar.github.io/illustrated-transformer/
  - Best fast mental model for attention and transformers without reading papers.

- Andrej Karpathy — Intro to Large Language Models
  - https://www.youtube.com/watch?v=zjkBMFhNj_g
  - Long, but practical. Good for getting from “I can code” to “I understand how LLM systems are put together.”

- OpenAI Voice Agents guide
  - https://platform.openai.com/docs/guides/voice-agents
  - Good framing on S2S versus chained architectures and why transport choice matters.

- OpenAI Realtime conversations guide
  - https://platform.openai.com/docs/guides/realtime-model-capabilities
  - Read this if you want to understand the realtime session/event model better.

- OpenAI Realtime WebSocket guide
  - https://platform.openai.com/docs/guides/realtime-websocket
  - This matters because the current live server path is websocket-based.

- OpenAI Voice Activity Detection guide
  - https://platform.openai.com/docs/guides/realtime-vad
  - This matters because interruption and turn-taking are central to voice UX.

- Twilio Media Streams Overview
  - https://www.twilio.com/docs/voice/media-streams
  - This is core because Twilio Media Streams are how the live call audio gets into our backend.

- Twilio Voice JavaScript SDK docs
  - https://www.twilio.com/docs/voice/sdks/javascript
  - Important because the current repo includes a browser softphone path for testing.

- Twilio Device docs
  - https://www.twilio.com/docs/voice/sdks/javascript/twiliodevice
  - Relevant for understanding browser calling setup and Twilio client behavior.

- Google Gemini Live guide
  - https://ai.google.dev/gemini-api/docs/live-guide
  - Read this to understand what the Google side looks like if we restore true provider optionality.

### Important, but after the above
- Google Gemini Live API reference
  - https://ai.google.dev/api/live
  - Useful if you want message/event-level detail.

- OpenAI guide: Using realtime models
  - https://platform.openai.com/docs/guides/realtime-models-prompting
  - Good for understanding how prompting differs in realtime speech-to-speech systems.

- OpenAI practical guide to building agents
  - https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/
  - Useful for framing constrained agent design without overcomplicating things.

- Anthropic: Building Effective AI Agents
  - https://www.anthropic.com/research/building-effective-agents/
  - Worth reading because it pushes against fake complexity and argues for simple composable patterns.

## 19. What I consider the next stop after this packet

After you finish this packet, the next stop is not random browsing.

I want you to:
- trace the current live path from Twilio ingress to packet output
- understand exactly which endpoints are in play and why
- compare the intended provider-abstraction story with the current OpenAI-specific implementation
- compare the older deterministic scoring lineage with the current urgency/completeness/confidence logic
- identify where the voice system is solid, where it is drifting, and where it is fragile

If your notes are useful, they should answer questions like:
- what is the real current architecture, not the idealized one?
- what would break first under real production pressure?
- where should deterministic scoring be made stronger again?
- what parts of the live path are too coupled right now?
- what should be fixed before trusting this system for serious manual audio testing?

That is the mindset I want from you.

Not “cool voice bot.”
Not “LLMs are magic.”
Not “maybe we can add more tools.”

I want useful technical judgment on a constrained intake product from Privacce Labs LLC that has to work for a law firm in the real world, not just in a demo.

