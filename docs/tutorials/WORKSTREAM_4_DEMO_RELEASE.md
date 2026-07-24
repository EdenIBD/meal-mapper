# W4 — Notebook, presentation and release

## Purpose

Make the science visible, executable and resilient under live-demo pressure.
This workstream integrates others; it does not reimplement their rules inside
the notebook.

## Owned files

- `notebooks/foodgraph_demo.ipynb` and notebook contract tests;
- `scripts/preflight.py`;
- `frontend/`, `src/foodgraph/api.py` and Workbench browser verification;
- demo script, release checklist and presentation deck;
- final README and handoff documentation.

## Build sequence

1. Keep notebook sections in causal order: contract → graph → retrieval → safe
   query → provenance → agent → evaluation → limitations.
2. Import functions from `src/foodgraph`; never copy business rules into cells.
3. Print generated Cypher before execution and show validation/`EXPLAIN`.
4. Show URL and capture time beside grounded claims.
5. Run both agent replays and display concise trace events plus the Evidence
   Certificate.
6. Load the committed evaluation result and explain both the numbers and their
   limitations.
7. Keep the committed notebook clean: no outputs, execution counts, absolute
   machine paths or credentials.
8. Build a concise deck around problem, graph, controlled agent, repair,
   certificate, measured results and limitations.
9. Keep the Workbench split into focused Ask, Conversations, Graph, Query,
   Audit, Evaluation, Data and System pages. Do not duplicate graph or safety
   rules in React.
10. Verify the four executable workspaces against the real local API, including
    one rejected write query, the deterministic agent replay, a source
    follow-up, a previous-result allergen filter and New conversation.
11. Verify Conversations at 1440/768/375, including thread autoscroll,
    clickable HTTPS evidence links and an unsupported replay error that keeps
    the certified history visible.
12. Rehearse on the primary and backup laptop using the same commit and hash.

## One-command gate

```bash
python scripts/preflight.py --include-notebook
```

This validates artifacts and tests, builds the frontend, checks local Neo4j
and executes the notebook offline. It does not reset/import the database or run
the non-deterministic live-model benchmark unless
`--include-live-evaluation` is supplied.

Run the measured benchmark separately when its non-zero `30/32` exit is
acceptable and the report needs regeneration:

```bash
python scripts/run_competition_evaluation.py
```

## Live sequence

1. promise: grounded, queryable, auditable;
2. frozen data and graph neighborhood;
3. vector + graph evidence answer;
4. rejected and repaired Cypher;
5. multi-step search→audit agent trace;
6. bounded contextual source/allergen follow-up and deterministic Evidence Record;
7. honest 32-case benchmark report and retrieval comparison;
8. explicit limitations and fallback plan.

## PR handoff

Include a preflight transcript, rendered slide overview, offline notebook
result, Workbench browser matrix, presentation duration and backup-laptop
rehearsal. No screenshots may contain credentials.

## Questions a jury may ask

- Which result is measured and which is merely illustrative?
- What remains functional without internet or an LLM?
- How can another laptop reproduce the exact result?
- What would need to change before production use?
