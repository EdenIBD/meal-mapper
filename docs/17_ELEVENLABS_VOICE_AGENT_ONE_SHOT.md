# FoodGraph ElevenLabs Voice Agent — One-Shot Implementation Handoff

> Privacy-contract update (2026-07-24): the shipped call mode no longer exposes
> or persists spoken-word transcripts. ElevenLabs Scribe still converts speech
> to text transiently so FoodGraph can understand it, but call turns use
> `private_call`, remain process-local, are omitted from saved chats and
> activity history, and are deleted when the call ends. The call controller is
> mounted at app-shell level so allowlisted navigation commands can move between
> FoodGraph pages without disconnecting it.

## 1. Purpose

This document is the canonical handoff for implementing the FoodGraph voice
agent in a fresh Codex conversation without relying on the previous chat
history.

The implementation must add ElevenLabs as a voice input/output layer over the
existing FoodGraph intelligence. It must not create a second knowledge agent,
move factual reasoning into ElevenLabs, or weaken the evidence and safety
contracts already present in the project.

Project root:

```text
/Users/teo/Downloads/Knowledge Graphs Session 2/foodgraph-competition-reference
```

Supporting course context:

```text
/Users/teo/Downloads/Conversational AI Session 2/slides/Conversational AI.pdf
```

## 2. Product context

FoodGraph is a local, authenticated, multi-page knowledge-graph application
built around:

- a local Neo4j `foodgraph` database;
- an authoritative committed Open Food Facts snapshot;
- semantic product retrieval;
- validated Text2Cypher;
- graph traversal and provenance;
- an Evidence Agent with bounded tools;
- evidence certificates;
- persistent local accounts, preferences, activity and saved recipes;
- a deterministic Recipe Studio;
- a multi-turn Conversations workspace;
- a React/Vite frontend and FastAPI backend.

The voice agent must become a multimodal interface to these capabilities, not a
generic voice chatbot.

## 3. Existing contracts that must remain authoritative

The current Evidence Agent exposes three narrow tools:

1. `foodgraph_search_products`
2. `foodgraph_query_graph`
3. `foodgraph_audit_claim`

The model must never receive:

- direct Neo4j credentials;
- filesystem access;
- arbitrary Python execution;
- arbitrary write-capable Cypher;
- the ability to invent evidence.

Factual answers must continue to follow:

```text
Question
  → semantic retrieval or validated graph query
  → graph traversal
  → evidence audit
  → evidence certificate
  → deterministic visible answer
```

Voice adds:

```text
Microphone
  → streaming speech-to-text
  → transient internal transcript and automatic VAD commit
  → existing FoodGraph conversation endpoint
  → existing evidence pipeline
  → certified visual result
  → short voice-safe rendition
  → streaming text-to-speech
```

The spoken answer and the visual answer must derive from the same certified
payload.

## 4. Recommended architecture

### 4.1 Responsibility boundaries

#### Browser/frontend

- asks for microphone permission only after an explicit user action;
- captures audio;
- displays call state without exposing spoken-word transcripts;
- exposes start-once, mute, type-instead, end and interrupt controls;
- renders the conversation, graph, products, recipe and evidence certificate;
- plays streamed speech;
- never contains permanent ElevenLabs credentials;
- retains a complete text-only fallback.

#### FastAPI backend

- authenticates the FoodGraph user;
- creates temporary voice sessions or proxies the provider connection;
- holds ElevenLabs secrets in environment configuration;
- submits final transcripts to the existing conversation service;
- converts certified agent payloads into short spoken text;
- records safe voice activity and latency metrics;
- never stores raw audio by default.

#### ElevenLabs

- provides the audio transport and/or STT/TTS capabilities selected during
  implementation;
- does not own FoodGraph facts, graph queries, product rules or evidence;
- receives only the minimum audio, transcript and response text required for a
  voice turn;
- invokes FoodGraph only through explicitly defined narrow tools or the local
  voice gateway.

#### FoodGraph core

- remains the only factual brain;
- owns retrieval, validated querying, audit, evidence, recipes and user data;
- rejects unsupported or unsafe requests;
- returns certified structured payloads for both UI and speech.

### 4.2 Provider abstraction

Do not scatter ElevenLabs-specific calls across React components or core graph
code. Add one small provider boundary, for example:

```text
VoiceProvider
  connect()
  disconnect()
  startListening()
  stopListening()
  interrupt()
  onPartialTranscript()
  onFinalTranscript()
  speak()
```

The concrete first adapter is ElevenLabs. The boundary should remain small
enough to replace later, but must not introduce speculative infrastructure.

## 5. Complete functional scope

### 5.1 Voice conversation

The authenticated user can:

- start one hands-free voice session with an explicit click;
- speak naturally while VAD detects pauses and commits turns automatically;
- see listening, thinking and speaking state without a transcript;
- submit committed transcripts to the existing Conversations flow without
  pressing the microphone again;
- receive synchronized spoken and visual answers;
- interrupt speech simply by beginning the next turn;
- continue a contextual conversation;
- switch to typing at any time;
- retry a failed audio operation without losing the text conversation.

### 5.2 Supported FoodGraph tasks

Voice must support the same grounded tasks as text:

- product discovery;
- product, brand, category, ingredient and allergen filtering;
- Nutri-Score questions;
- semantic alternatives;
- evidence and source follow-ups;
- comparison of certified products;
- selected-product graph inspection;
- safe, bounded Text2Cypher paths already supported by the application.

Examples:

- “Find chocolate spreads.”
- “Which of those declare milk?”
- “Compare the first two.”
- “How do we know?”
- “Show me the source.”
- “Which one has the better Nutri-Score?”

Romanian equivalents must also work:

- „Găsește creme de ciocolată.”
- „Care dintre ele declară lapte?”
- „Compară primele două.”
- „De unde știm?”
- „Arată-mi sursa.”

### 5.3 Recipe Studio integration

After the core voice conversation works, support:

- creating a recipe request from voice;
- setting servings;
- excluding declared allergen markers;
- replacing selected products;
- reading a short nutrition summary;
- opening the result in Recipe Studio;
- saving a recipe only after explicit confirmation.

Example:

```text
User: Create an oat breakfast for two without declared milk.
FoodGraph: I prepared a two-serving oat breakfast using certified snapshot
products. I displayed the ingredients and nutrition estimate. Would you like
me to save it?
```

No save, publish, delete or other state-changing action may be executed without
an explicit confirmation turn.

### 5.4 Navigation

Support only useful contextual navigation initially:

- open selected product in Graph Explorer;
- show evidence;
- open the generated recipe;
- open conversation history.

Do not prioritize generic voice control of every button or page.

## 6. Spoken-answer contract

The voice must not read raw IDs, hashes, URLs, Cypher or long evidence ledgers.

Visual response:

- complete product data;
- graph;
- evidence cards;
- source URLs;
- identifiers;
- generated Cypher when relevant.

Spoken response:

- short;
- conversational;
- based only on certified fields;
- optimized for listening;
- ends with one useful next action when appropriate.

Example:

```text
I found five relevant products. The first is Pâte à tartiner noisettes cacao.
It declares milk and nuts and has Nutri-Score E. I displayed the verified
source. Would you like me to compare the first two results?
```

Implement a deterministic `VoiceAnswerFormatter` over the certificate or other
certified structured payload. Do not let a free-form voice model independently
summarize graph facts.

When relevant, say “I displayed the source” rather than reading the URL aloud.

## 7. Interaction state machine

Use one explicit session state machine and one source of truth:

```text
inactive
  → connecting
  → listening
  → thinking
  → speaking
  → listening
```

Any active state may transition to:

```text
muted
error
inactive
```

Requirements:

- controls must never allow two simultaneous turn submissions;
- a new turn interrupts current playback;
- navigating keeps the call mounted in the app shell;
- logout terminates the provider session;
- network/provider errors retain only the private in-process call context;
- agent errors show a specific safe message;
- no generic “HTTP 500” message is exposed to the user.

## 8. UI and UX specification

Primary home for voice:

```text
Conversations workspace
```

Do not add a large floating microphone across every page in the first version.

Required controls:

- clear microphone button;
- listening indicator;
- subtle input-level animation;
- private call-state caption;
- one text field and send button as a complete fallback;
- mute, type-instead and end-session actions;
- interrupt-speaking action;
- replay spoken response;
- text-only fallback.

Required qualities:

- professional, clean and restrained;
- no decorative 3D globe;
- no excessive gradients, glow, particles or fake “AI” decoration;
- no layout jumps between voice states;
- keyboard accessible;
- visible focus;
- screen-reader labels;
- respects reduced-motion preference;
- responsive at desktop, tablet and narrow mobile widths;
- state must be understandable without relying only on color.

Use the existing FoodGraph design system and components before adding new
dependencies.

## 9. Security and privacy

- Store permanent ElevenLabs credentials only in local backend environment
  configuration.
- Never commit credentials.
- Never send credentials to the browser.
- Prefer a short-lived provider token/session created by an authenticated
  backend endpoint when supported.
- Otherwise proxy the provider operation through FastAPI.
- Request microphone permission only after clicking the microphone control.
- Do not retain raw audio by default.
- Do not persist call-mode transcripts; keep only the bounded process-local
  context required for the active call.
- Provide conversation deletion.
- Redact credentials and sensitive configuration from logs and error payloads.
- Do not send whole graph fixtures or unrelated user history to ElevenLabs.
- Keep Open Food Facts disclaimers: declarations are not proof of physical
  absence and FoodGraph does not provide medical certification.

## 10. Persistence

Current conversation sessions are bounded and process-local. Activity storage
already supports a `voice` kind, but that is not a complete voice-conversation
history.

Implement the minimum coherent persistence model:

- authenticated user owns conversations;
- conversation has an ID, title, language and timestamps;
- saved text turns store user text, certified assistant text, mode and evidence
  references; private call turns are not persisted;
- store provider metadata only when useful for diagnostics;
- do not store raw audio unless a later explicit opt-in feature requires it;
- cap history and support deletion;
- activity journal must not contain private call transcript content.

If durable conversation persistence would risk destabilizing the first
vertical slice, deliver it in a separate verified phase after voice transport,
but do not silently claim it exists.

## 11. Configuration

Add documented environment variables without real values. Exact names may be
adapted to ElevenLabs’ current official SDK/API after checking its current
documentation.

Expected categories:

```text
FOODGRAPH_VOICE_PROVIDER=elevenlabs
ELEVENLABS_API_KEY=
ELEVENLABS_VOICE_ID=
FOODGRAPH_VOICE_DEFAULT_LANGUAGE=ro
FOODGRAPH_VOICE_SAVE_TRANSCRIPTS=false
FOODGRAPH_VOICE_SAVE_AUDIO=false
```

Do not guess obsolete ElevenLabs endpoints or SDK calls. Confirm the current
official integration path before implementation.

## 12. Recommended delivery phases

### Phase 0 — Baseline

- inspect current dirty worktree without overwriting unrelated changes;
- run current backend and frontend tests;
- verify authentication, Conversations, Ask FoodGraph and Recipe Studio;
- record current failures separately from voice work;
- read current ElevenLabs official documentation;
- produce the exact implementation checklist.

### Phase 1 — Secure voice gateway

- environment configuration;
- authenticated temporary-session or proxy endpoint;
- provider adapter;
- safe error mapping;
- unit tests for authentication, missing configuration and redaction.

### Phase 2 — Hands-free private call

- microphone permission;
- start once, mute and end;
- provider VAD and automatic turn commit;
- accessible listening/thinking/speaking state without transcript text;
- responsive accessible controls;
- text fallback;
- browser verification.

### Phase 3 — Certified voice response

- send transcript through existing conversation API;
- preserve multi-turn context;
- deterministic voice formatter;
- streamed speech playback;
- captions;
- interrupt/barge-in;
- synchronize cards, graph and evidence with the spoken result.

### Phase 4 — Conversation persistence

- user-owned conversations and turns;
- text-chat history only; call turns remain ephemeral;
- deletion;
- safe retention caps;
- activity links;
- no raw audio storage by default.

### Phase 5 — Recipe voice actions

- recipe request;
- servings and exclusions;
- open Recipe Studio;
- explicit confirmation for save/publish/delete;
- deterministic nutrition and evidence responses.

### Phase 6 — Evaluation and polish

- voice benchmark;
- latency instrumentation;
- Romanian and English tests;
- product-name recognition tests;
- interruption tests;
- error recovery;
- responsive and accessibility audit;
- presentation-ready demonstration path.

## 13. Evaluation plan

Measure at least:

- speech recognition Word Error Rate;
- product/entity recognition success;
- task completion rate;
- retrieval precision;
- evidence coverage;
- unsupported factual claim count;
- time to first partial transcript;
- time to final transcript;
- agent/evidence latency;
- time to first spoken audio;
- total turn latency;
- interruption success rate;
- recovery from provider failure;
- Romanian and English performance.

Every factual spoken answer in the release path must have a visible evidence
certificate. Unsupported factual claims target:

```text
0
```

## 14. Canonical presentation scenario

1. Sign in.
2. Open Conversations.
3. Select “Start voice conversation” once.
4. Say: “Find chocolate spreads.”
5. Show the private listening state without transcript text.
6. FoodGraph displays products, graph and evidence.
7. FoodGraph gives a concise spoken answer.
8. Ask: “Which of those declare milk?”
9. FoodGraph uses certified conversational context.
10. Ask: “How do we know?”
11. FoodGraph displays the source and certificate.
12. Ask: “Create a two-serving oat breakfast without declared milk.”
13. FoodGraph opens the prepared recipe.
14. FoodGraph asks before saving.
15. Confirm the save.
16. Open the saved recipe and conversation history.

## 15. Stop condition

The voice-agent implementation is complete only when:

- an authenticated user can finish the canonical scenario;
- Romanian and English voice turns work;
- call states are visible while spoken words remain private;
- text input remains fully functional;
- spoken and visual answers use the same evidence-backed result;
- voice playback can be interrupted;
- provider failures degrade to text without losing the conversation;
- permanent provider credentials never reach the browser;
- raw audio is not persisted by default;
- state-changing recipe actions require confirmation;
- tests pass;
- Playwright verifies all major interactions in the real UI;
- desktop, tablet and mobile screenshots show no clipping or overlap;
- no console errors or unhandled failed requests occur in the canonical flow;
- documentation contains setup, limitations and demo instructions;
- actual verification evidence is reported honestly.

## 16. Explicit non-goals for the first release

- replacing the FoodGraph Evidence Agent with an ElevenLabs agent brain;
- arbitrary voice-generated Cypher;
- voice-controlled graph mutations;
- always-listening hotword detection;
- telephony;
- omnichannel enterprise deployment;
- raw audio archives;
- medical or allergen-safety certification;
- generic voice navigation for every application control;
- speculative multi-provider infrastructure beyond one small adapter boundary.

## 17. Risks

| Risk | Mitigation |
|---|---|
| Product names are transcribed incorrectly | Show/edit transcript, use domain terms where supported, benchmark names |
| Voice sounds correct while the fact is unsupported | Speak only from certified structured payloads |
| Provider outage breaks the app | Preserve complete text flow and transcript |
| Latency is too high | Stream transcript/audio and instrument every stage |
| Voice API key leaks | Backend-held secret and temporary browser sessions |
| Audio continues after navigation | Central lifecycle cleanup and abort controllers |
| Voice actions mutate data unexpectedly | Explicit confirmation for every write |
| Conversation history grows without bounds | Per-user caps, pagination and deletion |
| UI becomes “AI slop” | Reuse design system, restrained motion, real state labels |
| Existing dirty worktree is overwritten | Inspect status and edit only scoped files |

## 18. One-shot prompt for a new Codex conversation

Copy the prompt below into a new conversation opened at the project root.

```text
Work in:
/Users/teo/Downloads/Knowledge Graphs Session 2/foodgraph-competition-reference

Implement the FoodGraph ElevenLabs voice agent end to end, using this document
as the canonical implementation specification:
/Users/teo/Downloads/Knowledge Graphs Session 2/foodgraph-competition-reference/docs/17_ELEVENLABS_VOICE_AGENT_ONE_SHOT.md

Also use the complete course context from:
/Users/teo/Downloads/Conversational AI Session 2/slides/Conversational AI.pdf

First inspect AGENTS.md, the current dirty worktree, architecture, API,
conversation/evidence/identity code, frontend design system, tests and current
runtime. Preserve all existing user changes. Do not reset, replace or clean the
worktree.

Use loop engineering and execute the complete specification phase by phase
until the stop condition is genuinely satisfied. Do not stop after producing a
plan. Keep FoodGraph as the factual brain and ElevenLabs only as the voice
transport/input/output layer. Reuse the existing conversation endpoint,
Evidence Agent, bounded tools, Neo4j queries, evidence certificates,
authentication, recipes and activity infrastructure.

Before coding provider calls, verify the current official ElevenLabs
documentation. Never invent endpoints or SDK APIs. Do not expose permanent
provider credentials to the browser and do not commit secrets. Use a
backend-created temporary session/token when the current ElevenLabs API
supports it; otherwise use a secure local backend proxy.

Build a professional, restrained and accessible voice experience in the
Conversations workspace:
- a start-once hands-free session with automatic VAD turns;
- microphone permission on explicit action;
- private call-state captions without spoken-word transcript;
- submit through the existing conversation flow;
- synchronized graph/cards/evidence;
- short deterministic spoken answers derived from the certified payload;
- captions;
- stop, cancel, replay and barge-in;
- Romanian and English;
- complete text fallback;
- no raw audio persistence by default.

Add user-owned conversation persistence and recipe voice actions without
duplicating the activity journal. Require explicit confirmation for save,
publish, delete or any other state-changing action.

Follow DRY, SOLID, KISS and YAGNI. Use existing dependencies and components
first. Do not add decorative AI effects or speculative abstractions.

Run backend tests, frontend tests/typecheck/build, security/config checks and
Playwright against the real interface. Verify authentication, microphone
states, transcript flow, contextual follow-ups, certified voice answers,
interruption, provider failure fallback, recipe confirmation, logout cleanup,
desktop/tablet/mobile layouts, keyboard access, reduced motion, browser
console and failed network requests.

If real ElevenLabs credentials are absent, complete and verify the provider
boundary, secure session endpoint, mocked contract tests and the full UI using
a clearly labelled local test adapter. Do not claim the real provider path
works until it has been tested with credentials. Stop only at a genuine
external credential blocker or after every acceptance criterion in section 15
passes.

Maintain a concise progress plan during work. At the end, update the project
documentation and provide an honest report of changed files, commands/tests,
real-browser verification, remaining external blockers and exact manual steps
needed for the ElevenLabs credential check.
```

## 19. Inputs the implementation conversation may still need

Do not paste secrets into chat. Configure them locally in the project
environment only.

Potential external inputs:

- an active ElevenLabs account;
- the ElevenLabs API key stored locally;
- selected ElevenLabs agent/voice IDs if required by the current integration;
- approval for any paid provider usage;
- browser microphone permission;
- confirmation of the preferred default language and voice.

Defaults when no preference is supplied:

- provider: ElevenLabs;
- primary language: Romanian;
- secondary language: English;
- interaction: start once, then speak naturally;
- call transcript persistence: disabled;
- raw audio persistence: disabled;
- voice writes: confirmation required;
- text fallback: always available.

## 20. Implementation status

The technical vertical slice is implemented:

- the browser uses ElevenLabs Scribe Realtime through a backend-minted,
  single-use token; it never receives the permanent API key;
- provider VAD commits natural pauses automatically, and partial speech
  interrupts current playback (barge-in);
- the local FoodGraph conversation runtime remains the factual brain; no
  ElevenLabs conversational agent is created;
- the backend owns streaming TTS requests and accepts playback only for a
  server-held, owner-bound certified turn;
- FoodGraph produces the certified answer before a deterministic voice-safe
  formatter creates the spoken text;
- playback is interruptible, call state remains visible across navigation, and
  text remains available in the same composer;
- authenticated text conversations are owner-scoped, capped and individually
  deletable; private call turns and raw audio are not stored;
- a voice recipe brief supports servings and common allergen exclusions, while
  saving remains a private draft behind explicit typed or spoken confirmation;
- text mode remains available when microphone permission, network or the voice
  provider is unavailable.

Local unit, type, production-build and responsive-browser checks use provider
test doubles and do not consume ElevenLabs credits. A final Romanian/English
microphone rehearsal remains an explicit operator check because it necessarily
invokes the paid provider.

Current provider contracts were checked against the official ElevenLabs
documentation:

- [Client-side Scribe Realtime streaming](https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/client-side-streaming)
- [Single-use token API](https://elevenlabs.io/docs/api-reference/tokens/create)
- [Scribe Realtime WebSocket API](https://elevenlabs.io/docs/api-reference/speech-to-text/v-1-speech-to-text-realtime)
- [API authentication](https://elevenlabs.io/docs/api-reference/authentication)
