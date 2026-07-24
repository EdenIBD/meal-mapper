# FoodGraph Conversational AI — Loop Spec

> Historical scope note (2026-07-24): this loop delivered the original
> process-local text contract. Authenticated persistence and hands-free voice
> now extend it through `docs/16_RECIPE_NETWORK_IDENTITY_LOOP_SPEC.md` and
> `docs/17_ELEVENLABS_VOICE_AGENT_ONE_SHOT.md`. The eight-turn in-memory session
> remains the live execution context; certified text/voice turns may also be
> saved to the authenticated local workspace when transcript persistence is
> enabled. Raw audio is not saved.
>
> Privacy-contract update (2026-07-24): call mode now always sends
> `private_call=true`; its transcript is transient, omitted from chat and
> activity persistence, and cleared with the process-local call session.

## Objective

Add real, bounded multi-turn text conversations without weakening FoodGraph's
grounding, read-only query policy or evidence certificate. Voice remains a
future input/output adapter over this text contract; ElevenLabs and Onlim are
not runtime dependencies in this loop.

## Success and stop condition

- the server owns an opaque conversation ID and an ephemeral turn history;
- a session accepts at most eight turns and the process retains at most 64
  sessions;
- a new turn can use the previous certified product set for explicit follow-up
  operations;
- “show the source / how do we know?” reuses the previous evidence certificate
  instead of asking the model to invent provenance;
- “which of them declare `<allergen>`?” filters only the previous certified
  product IDs and audits every returned claim;
- “compare the first two” compares only fields in the captured fixture and
  preserves the previous sources;
- unsupported replay follow-ups are rejected honestly; they are never answered
  by an unrelated canned replay;
- live free-form follow-ups receive a compact history of deterministic answers,
  but every new factual answer must still pass the existing Search → Audit
  contract;
- sessions are process-local, are never written to Neo4j or disk and disappear
  on API restart;
- the Conversations page shows the full current thread, a New conversation
  action and the evidence state for the latest turn;
- Python tests, TypeScript, production build and real-browser conversation
  checks pass.

## Non-goals

- no durable user accounts, cloud chat history or cross-device sync;
- no graph writes and no arbitrary model-generated Cypher execution;
- no medical, allergy-safety or product-recommendation advice;
- no claim that pronoun resolution is universal;
- no streaming or WebSocket infrastructure in this loop;
- no microphone, speech-to-text, text-to-speech or voice vendor selection;
- no production deployment, GitHub mutation or credential changes.

## Conversation contract

### Session boundary

- `session_id` is an opaque, random, URL-safe identifier.
- The client may omit it only for the first turn.
- A session is locked to its creation mode (`live` or `replay`).
- The server returns `turn_count`, `max_turns` and `can_continue`.
- “New conversation” clears the process-local session and local UI history.

### Supported contextual references

1. **Provenance follow-up**
   - Examples: “How do we know?”, “Show the source”, “De unde știm?”
   - Resolution: deterministic certificate reuse; zero new model/tool calls.
2. **Allergen filter over the previous result set**
   - Examples: “Which of them declare milk?”, “Care dintre ele declară lapte?”
   - Resolution: intersect the previous certified product IDs with the frozen
     fixture, then run the trusted Audit operation for each returned claim.
3. **Comparison of the first two previous products**
   - Examples: “Compare the first two”, “Compară primele două.”
   - Resolution: deterministic comparison of product name, Nutri-Score and
     declared label allergens from the captured fixture; retain source links
     and the missing-declaration warning.
4. **Other follow-ups**
   - Live mode: pass only compact deterministic user/assistant history to the
     bounded Evidence Agent, then require a fresh Search → Audit certificate.
   - Replay mode: reject with an actionable message because the committed
     replay cannot truthfully simulate an arbitrary model response.

## Data minimization and safety

- Store only the current process's bounded questions and secret-safe response
  payloads.
- Never persist sessions to a file, browser storage or Neo4j.
- Never put credentials, raw client objects or exception internals in a turn.
- Evict the least recently used session when the 64-session limit is reached.
- Reject mode changes and turns beyond the fixed budget.
- Continue to render factual prose from trusted tool/fixture evidence, not from
  free-form model prose.

## API shape

```text
POST /api/conversations/turn
{
  "session_id": "optional-on-first-turn",
  "mode": "live | replay",
  "question": "..."
}

DELETE /api/conversations/{session_id}
```

The POST response returns the opaque session ID, the latest `AgentResponse`,
the bounded turn history and continuation metadata. The existing
`POST /api/agent` endpoint remains available for the one-shot demo contract.

## Implementation loop

1. Add a small process-local session store with explicit caps and tests.
2. Add deterministic contextual resolvers that accept only previous certified
   IDs/evidence.
3. Extend the runtime with compact live history while preserving the existing
   one-shot endpoint and six-step evidence gate.
4. Add the conversation endpoints and secret-safe error mapping.
5. Connect the Conversations page to the session endpoint and render all turns.
6. Add New conversation, limit/status copy and accessible loading/error states.
7. Run unit/API/frontend checks and exercise initial + follow-up turns in a
   real browser.
8. Record residual limitations and stop before voice integration.

## Verification matrix

| Requirement | Check | Hard gate |
|---|---|---|
| Session caps and eviction | unit tests | yes |
| Session mode cannot change | unit/API tests | yes |
| Provenance follow-up reuses certificate | unit/API test | yes |
| Contextual allergen filter audits claims | unit test | yes |
| Replay never fakes unsupported follow-up | API test | yes |
| Existing one-shot agent is unchanged | existing agent/API tests | yes |
| Full thread renders | browser live/replay check | yes |
| New conversation clears state | browser + API check | yes |
| No console errors/overflow | 1440/768/375 browser check | yes |
| Voice vendor | ElevenLabs speech I/O only | yes |
