# Global roadmap

This roadmap is the merge contract for four contributors working on four laptops. The fast track targets one focused day; Days 2-3 are reserved for verification and presentation polish, not new product scope.

## Outcome and hard boundaries

The release is done when a fresh laptop can validate the committed fixture,
rebuild local Neo4j, run the three KG flows plus both agent replays, reproduce
the 32-case evaluation and execute `notebooks/foodgraph_demo.ipynb` without
network access. The tool-evidence gate and machine-readable Evidence Record must pass.

Keep the polished web Workbench local and narrow; do not add a cloud database, live-data requirement, recommendation engine, or generalized ontology. Open Food Facts records are crowdsourced label evidence, not medical, nutritional, or allergy advice.

## Integration status

G0-G8 and competition gates G10-G11 pass on the primary laptop for snapshot
`off-20260721-e383affaf5f5`. This includes all 130 committed embeddings, 123
tests, Neo4j smoke, an honestly generated 32-case benchmark report and forced-offline notebook execution.
G12 also passes for the multi-page Workbench and bounded Conversations at
desktop, tablet and mobile widths. G9, the clean-clone rehearsal on another laptop, remains open; do not create
`demo-v1` until that physical gate passes.

## Workstreams and ownership

| Workstream | Owner | Owned surface | Handoff |
|---|---|---|---|
| W1 - Data & Evaluation | Unassigned | fixture, validation, benchmark contract and report | Reproducible evidence and expectations |
| W2 - Graph & Provenance | Unassigned | schema, import, vectors, provenance and smoke | Idempotent queryable graph |
| W3 - Retrieval & Agent | Unassigned | GraphRAG, safe query, three tools, bounded sessions, gate/evidence record | Controlled contextual Evidence Agent |
| W4 - Demo & Release | Unassigned | Workbench conversation UI, notebook, preflight, deck, rehearsal | Verified live deliverable |

Names are assigned after the team reviews the completed reference. The detailed
reconstruction sequence lives in `docs/tutorials/`; the older person-numbered
roadmaps remain historical planning context.

## Critical path

```mermaid
flowchart LR
    G0["G0: contracts locked"] --> F["Foundation works"]
    F --> D["Fixture validated"]
    D --> G["Graph imported twice"]
    G --> R["Retrieval + Text2Cypher"]
    G --> A["Provenance audit"]
    R --> N["Notebook integrated"]
    A --> N
    N --> C["Clean-laptop rehearsal"]
    C --> T["demo-v1 tag"]
```

P2, P3, and P4 may build against a tiny contract fixture after G0, but integration branches must rebase onto the accepted P1 fixture and P2 importer before merge.

## Phases, milestones, and gates

| Phase | Target | Parallel work | Exit gate |
|---|---:|---|---|
| 0. Contract lock | 30-45 min | All four review scope, schema, fixture, commands, and three questions | **G0:** no unresolved contract disagreement; paths and owners recorded |
| 1. Foundation and vertical slices | 60-90 min | P1 creates validator/fixture; P2 constraints/import skeleton; P3 guard/retrieval interfaces; P4 notebook shell/smoke matrix | **G1:** environment starts on two laptops; imports resolve; no secret is tracked |
| 2. Data and graph | 90-120 min | P1 finalizes 100-200 curated products and manifest; P2 imports nodes, relationships, facts, sources, and agents | **G2:** fixture hash/counts pass; **G3:** second import changes no counts and canonical structural queries return rows |
| 3. Query, grounding, and audit | 90-120 min | P3 builds embeddings/vector retrieval and guarded Text2Cypher; P4 verifies fact-to-source traversal and deterministic fallback | **G4:** all three canonical questions pass their acceptance checks |
| 4. Integration | 60-90 min | P4 integrates; P1-P3 fix only defects in their owned layer | **G5:** fresh kernel runs notebook top-to-bottom from the committed fixture with network disabled |
| 5. Release rehearsal | 45-60 min | Full team presents once; second laptop performs clean-clone run | **G6:** tests, secret scan, fixture hash, clean-laptop run, timing, and fallback all pass; tag `demo-v1` |

### Gate evidence

- **G0:** reviewed versions of this roadmap, architecture, data contract, individual roadmaps, and backlog.
- **G1:** exact quick-start commands succeed; `.env` remains ignored; `NEO4J_DATABASE=foodgraph` is used.
- **G2:** `python scripts/validate_fixture.py` exits 0 and prints the same SHA-256 and counts as `data/fixtures/manifest.json`.
- **G3:** `python scripts/import_graph.py` succeeds twice; node/relationship counts are identical; vector index reports `ONLINE` with dimension 768.
- **G4:** GraphRAG results are contained in retrieved context; generated Cypher is printed, accepted by the read-only guard, and passes `EXPLAIN`; audit traversal returns source URL, source field, source agent, capture time, and confidence.
- **G5:** notebook completes from a restarted kernel with live refresh disabled; LLM fallback is demonstrated once.
- **G6:** `python -m pytest -q`, `python scripts/smoke_test.py`, a tracked-file secret scan, and a second-laptop rehearsal pass.

## Merge order

Every branch starts from current `main`, addresses one issue, and rebases before handoff. Never force-push a shared branch.

1. **Contracts:** `docs/*` planning and accepted decisions. Freeze schema/fixture names at G0.
2. **Foundation:** environment, package skeleton, `.gitignore`, empty notebook/script entry points.
3. **Data:** normalized `products.json`, `manifest.json`, loader, and deterministic validator. G2 must pass.
4. **Graph:** constraints, idempotent import, provenance construction, vector-index creation, and structural smoke checks. G3 must pass.
5. **Retrieval & Query:** embedding/traversal retrieval and Text2Cypher guard. Rebase onto Graph; G4 query checks must pass.
6. **Audit & Demo:** provenance queries, evaluation, final notebook, deterministic fallbacks, and speaker flow. Rebase onto Retrieval & Query.
7. **Release:** integration-only fixes, clean-laptop evidence, and demo tag.

If two pull requests touch the same file, the later owner rebases and resolves it; do not merge competing versions. A contract change blocks dependent merges until `docs/08_DECISIONS.md` records the decision.

## One-day schedule and fallback

| Time | Team checkpoint |
|---|---|
| 09:00 | G0 contract lock; everyone creates a workstream branch |
| 10:30 | G1 foundation; tiny end-to-end slices run |
| 12:30 | G2 fixture merged |
| 14:00 | G3 graph merged and import repeated |
| 16:00 | G4 three flows pass individually |
| 17:30 | G5 notebook passes offline |
| 18:30 | G6 rehearsal and tag |

If behind by G3, reduce the fixture toward 100 high-coverage products, use the deterministic Text2Cypher fallback, and stop all polish. Do not remove provenance, read-only validation, fixture validation, or offline operation; those are product guarantees.

On Day 2, run the clean setup on all four laptops, fix portability defects, and rehearse twice. On Day 3, change only presentation wording, timing, and confirmed defects. Any feature proposal waits until after `demo-v1`.

## Daily coordination

- Ten-minute start: blockers, planned PR, and contract changes only.
- Handoff comment: changed files, exact commands run, result, known limitation, and next owner.
- Integrator merges only in the order above and records gate evidence in the relevant PR.
- At end of day, all laptops check out the same commit and confirm fixture SHA-256 and Neo4j counts.

## Release stop condition

Stop building the core when preflight, Workbench QA, deck QA and the
second-laptop rehearsal pass. A larger dataset, richer ontology, multi-agent
system, further UI surface or deployment is explicitly post-demo work.

## Implemented optional extension: ElevenLabs voice

The local Workbench now exposes a backend-owned ElevenLabs transport over the
existing Search, Query and Audit contracts. The browser records push-to-talk
audio, the backend proxies transcription and speech synthesis, and FoodGraph
remains the only reasoning and evidence layer. Voice remains optional: if the
provider or internet is unavailable, the text Workbench continues unchanged.
