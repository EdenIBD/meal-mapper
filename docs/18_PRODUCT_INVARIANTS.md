# FoodGraph Product Invariants

This is a compact working contract for future UI and implementation decisions.
It summarizes the authoritative documents; it does not replace their acceptance
criteria. When it conflicts with an earlier document, use the source-of-truth
order in `AGENTS.md` and record a decision in `docs/08_DECISIONS.md` before
changing a contract.

## Product promise

FoodGraph is a local-first, grounded, queryable and auditable knowledge-graph
assistant for a live course demo. A visible result must be traceable to the
committed Open Food Facts snapshot, its graph traversal and its provenance.
The notebook is the reproducibility baseline; the localhost Evidence Workbench
is the primary presentation surface.

## Non-negotiable evidence contract

1. The committed, validated snapshot and offline vectors are the authority;
   refresh/network/model access is optional and never required on stage.
2. Every factual output is grounded in returned product/fact/source evidence.
   Open Food Facts is crowdsourced label evidence, not medical, nutritional,
   allergy-safety or physical-absence advice.
3. Text2Cypher is generated from natural language, schema-allowlisted, visibly
   shown before result rows, validated, and passed through Neo4j `EXPLAIN`;
   the HTTP API accepts no raw Cypher.
   Rejection or reviewed fallback must be explicit.
4. Provenance answers expose the exact `Product → Fact → Source/Agent` path,
   stable IDs, source URL and field, capture time and extraction confidence.
5. The Evidence Agent is real but bounded: it can choose only
   `foodgraph_search_products`, `foodgraph_query_graph` and
   `foodgraph_audit_claim`; it has no direct Neo4j, filesystem, arbitrary
   Python or write capability. Its factual prose is rendered deterministically
   from tool evidence and its Evidence Record remains inspectable.
6. Agent replay is a first-class offline proof path. Live-model misses and
   benchmark failures stay visible; they must never be masked by oracle output.

## Workspace behavior

| Surface | Required behavior |
| --- | --- |
| Ask FoodGraph / Graph Explorer | Hybrid lexical/vector retrieval (or local lexical fallback), selected graph neighborhood and evidence ledger update together; search is not silently converted into unsupported hard filters. |
| Query Lab | Natural-language planning exposes generated candidate, guard, `EXPLAIN`, rows and any rejection/fallback; raw Cypher is never accepted from the browser. |
| Evidence & Audit | An authenticated local user submits an explicit product code plus `en:*` allergen. The direct, non-agentic flow returns either verified `Product → Allergen → Fact → Source` evidence (including source field, captured time and confidence) or a typed withheld result. |
| Conversations | Bounded live or replay agent turns, visible trace and deterministic Evidence Record; certified source/allergen/comparison follow-ups resolve from prior evidence, otherwise a new Search → Audit certificate is required. |
| Recipe Studio | Two fixture-bound templates, explicit product alternatives, 1–12 serving scale, deterministic label-based nutrition, conflict/coverage states, ordered preparation and source-backed graph. Revision-pinned Wikibooks recipes remain attributed external references even when saved; they never inherit FoodGraph certification or calculated nutrition. |
| Workspace history | Every explicit authenticated Ask, Explorer, Query, Audit, Agent, Recipe and retained voice interaction—including a safely summarized failed attempt—is stored under its local user without automatic pruning. Bootstrap previews are excluded. The global history rail searches and filters the complete server-side history, paginates it and can reopen the originating workspace. Deleting a saved conversation also removes its linked replay entries. |
| Evaluation / Data / System | Show verified runtime/snapshot metadata, safety boundaries, measured score and retained failures without overstating the result. |
| My workspace / voice | Local-only identity and user-owned drafts/history; publishing is explicit. Voice is an optional authenticated adapter over the same certified text flow and must preserve a text-only fallback. |

## Honest states, not decorative states

- A proof step is `Completed` only after its real operation succeeds.
- A step that is irrelevant to the current flow is `Not required for this
  trace`; it must not remain `Waiting` or imply a missing operation.
- A failed/unsafe/unavailable operation is visibly `Rejected`, `Withheld`,
  `Unavailable` or labelled `Reviewed fallback`, with the reason where useful.
- On **Evidence & Audit**, the path is target resolution → read-only audit
  traversal → evidence verification → rendered structured answer. The Agent
  is not required there. The audit response is `verified` or `withheld`;
  `product_not_found`, `allergen_not_declared` and `provenance_missing` are
  public reason codes. Missing snapshot evidence never proves physical absence.
- On **Conversations**, Agent execution is required. It must end in a
  completed deterministic answer/certificate, a truthful rejection/withheld
  state, or a visibly labelled replay/fallback—not a permanent `Waiting` row.
- Empty states invite the required input. They must not display a prebuilt
  pipeline as though background work is expected to happen automatically.

## Reproducibility and safety

- Use only local Neo4j database `foodgraph`; graph import is additive and
  idempotent. Never commit `.env`, credentials or secret-bearing notebook
  output; never expose browser credentials or a raw-Cypher endpoint.
- Keep the schema and code small: add data-model or UI abstractions only for a
  demonstrated question/contract. Do not duplicate graph or guard logic in the
  frontend.
- Keep sessions bounded and process-local unless a separate identity contract
  explicitly permits persistence. Raw voice audio is not persisted by default.
- Persisted activity and saved conversations are owner-scoped local graph data.
  Private-call voice turns always remain ephemeral; transcript persistence
  applies only to the legacy non-private voice API.
- Desktop, tablet and mobile retain keyboard access, visible loading/error/
  empty states, no page-level horizontal overflow and no console errors.

## Release truth

The claimed result is a reproducible, local demo: fixture validation, graph
import, offline notebook, Workbench flows, safety/provenance checks and a
clean-clone rehearsal. The current evaluator-v4 benchmark is **32/32**, with
all five hybrid retrieval anchors recorded directly from the live run.

## Source documents read

- `AGENTS.md`; `docs/00_LOOP_SPEC.md` through `docs/05_TEST_PLAN.md`
- `docs/08_DECISIONS.md` through `docs/17_ELEVENLABS_VOICE_AGENT_ONE_SHOT.md`
- `docs/roadmaps/PERSON_4_AUDIT_DEMO.md`, `README.md`, `DESIGN.md`,
  `DESIGN_REVIEW.md` and `design-qa.md`
- Course context: `Knowledge Graphs Session 2/README.md` and
  `Agentic AI Session 2/README.md`
