# W3 — Retrieval, safe queries and Evidence Agent

## Purpose

Turn user intent into controlled, read-only graph operations and allow a final
answer only after deterministic evidence requirements are satisfied.

## Concepts in simple language

GraphRAG uses the vector index to find candidates, then Cypher applies explicit
constraints and collects graph facts plus sources. Text2Cypher is untrusted
code: it is shown, checked against a narrow allowlist, explained, and only then
executed in a read transaction.

The agent is a bounded loop, not an autonomous computer. The model can request
only three JSON-defined tools. Python maps those names to trusted handlers. A
`RunContract` says which evidence is required before the loop begins. The
deterministic Evidence Record is created only if the gate passes; free-form
model prose is not certified.

## Owned files

- `src/foodgraph/retrieval.py`, `query.py`;
- `src/foodgraph/agent_tools.py`, `agent.py`, `evidence.py`;
- `src/foodgraph/conversation.py` and its bounded-session/context resolvers;
- `data/agent/*.json` replays;
- retrieval/query/agent/evidence/conversation tests.

## Build sequence

1. Build deterministic embedding text and require 768 finite numbers.
2. Retrieve vector candidates, traverse only the documented schema, enforce
   category/declared-marker rules, and return stable IDs plus sources.
3. Validate generated Cypher: one statement, allowed schema/clauses, no writes,
   procedures, comments or administration, and a literal `LIMIT 1..50`.
4. Run `EXPLAIN` before the read transaction; expose rejection as structured
   evidence rather than hiding it.
5. Define exactly three tool schemas and a local registry. Do not expose the
   driver or arbitrary execution.
6. Preserve the original structured question during repair.
7. Enforce the scenario budget (six model turns/tool calls in the competition
   search→audit flow) and redact secret-like trace keys.
8. Block premature prose, missing sources and unsupported stable IDs.
9. Record two reviewed replay scenarios: search→audit and reject→repair.
10. Add process-local conversation sessions capped at eight turns and 64
    retained sessions. Keep opaque IDs, immutable live/replay mode and no disk
    or Neo4j persistence.
11. Resolve source, previous-set allergen and first-two comparison follow-ups
    deterministically from the prior certificate. Reject other replay
    continuations; pass compact certified history to Live model only.

## Verification

```bash
python -m pytest -q \
  tests/test_retrieval.py tests/test_query.py tests/test_agent.py \
  tests/test_evidence.py tests/test_conversation.py
python scripts/run_competition_evaluation.py
```

Inspect the trace: the repair replay must show a failed query observation
followed by a passed one; the audit replay must contain a fact ID and source.

## PR handoff

Include tool sequence, step count, certificate, one unsafe-query rejection and
the exact distinction between replay and optional live-model mode. For the
conversation contract, include session caps, one deterministic source follow-up
and one honestly rejected unsupported replay follow-up.

## Questions a jury may ask

- Why is this genuinely agentic if replay mode is deterministic?
- What stops tool hallucination or direct database access?
- Can the model weaken the question while repairing Cypher?
- Why is the local guard not a complete security sandbox?
- What exactly is remembered between turns, for how long and where?
- Why can Replay answer only a small allowlisted family of follow-ups?
