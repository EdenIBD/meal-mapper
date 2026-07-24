# Person 4 - Audit and Demo

## Mission

Prove that FoodGraph's claims are auditable and integrate the four workstreams into the reproducible Jupyter notebook plus the local Evidence Workbench. The result is complete when a fresh laptop can run the notebook top-to-bottom offline and demonstrate the canonical flows through the Workbench in 8-10 minutes.

- **Issues:** `FG-010` through `FG-013`; coordinates shared release gate `FG-014`
- **Branch prefix:** `audit/`
- **Primary handoff:** release-ready notebook, checks, and live presentation package to the team
- **Scope limit:** one notebook, one local Workbench, one smoke-test path, and the agreed presentation; no additional application surface or deployment

## Ownership

| Owns | Proposed path |
|---|---|
| Provenance query/evaluation helpers | `src/foodgraph/audit.py` |
| Reproducibility baseline | `notebooks/foodgraph_demo.ipynb` |
| Local presentation surface | `frontend/` and the narrow API in `src/foodgraph/api.py` |
| End-to-end smoke command | `scripts/smoke_test.py` |
| Provenance and grounding checks | `tests/test_audit.py` |
| Notebook execution/output checks | `tests/test_notebook.py` |
| Demo flow and rehearsal notes | `docs/04_DEMO_SCRIPT.md` |

Person 4 integrates public interfaces from the other workstreams but does not duplicate or modify data normalization, graph import/schema, retrieval, embeddings, or Cypher guard logic. Notebook cells orchestrate library calls and render results; core logic remains in `src/foodgraph/`.

## Inputs and contracts

- Person 1 supplies a validated fixture digest, manifest metadata, known demo product IDs, and data limitations.
- Person 2 supplies an idempotently imported graph, exact schema/index names, count summary, and parameterized provenance traversal.
- Person 3 supplies serializable GraphRAG and Text2Cypher results, including retrieved IDs, sources, generated query, validation/`EXPLAIN` status, and fallback status.
- `audit.py` returns structured audit evidence: product ID, claim/fact ID, claim value, source URL, captured time, source field, source-community agent, and confidence. It excludes contributor identifiers and distinguishes extraction confidence from objective truth.
- The notebook must display generated Cypher before query results, supporting source/time next to relevant answers, and a visible fallback badge/message whenever deterministic artifacts are used.
- Notebook execution must never call the refresh API. Network/model calls are optional and failure must lead to the documented deterministic path.
- Local config uses only key names from `.env.example`; `.env` and executed outputs containing credentials remain untracked.

## One-day execution plan

### 0:00-0:30 - Contract lock and notebook skeleton

1. Confirm the three canonical questions and 8-10 minute sequence in `docs/04_DEMO_SCRIPT.md`.
2. Agree on example result objects with Persons 2 and 3 and known product IDs with Person 1.
3. Create the notebook section skeleton: setup, fixture proof, schema, GraphRAG, Text2Cypher, audit, evaluation, close.

**Checkpoint C0:** each owner confirms exactly where their output appears; notebook cells contain no duplicate business logic.

### 0:30-2:00 - FG-010: provenance and evaluation

1. Implement the parameterized audit lookup over Person 2's accepted provenance model.
2. Return all evidence fields needed by the canonical audit question and an explicit result when evidence is missing.
3. Add checks that cited product/fact/source IDs exist in Person 3's retrieved context.
4. Implement a small three-row pass/fail evaluation: grounded IDs, visible/read-only Cypher, and source-plus-time auditability.
5. Test incomplete provenance and unknown-confidence behavior without overstating truth.

**Checkpoint C1:** one canonical product/allergen claim traverses to `Fact`, `Source`, and `Agent` with source URL and capture time.

### 2:00-4:00 - FG-011: integrate the final notebook

1. Add setup/preflight cells that check fixture digest, required environment key presence without printing values, Neo4j database name, and index state.
2. Call the owners' modules for data proof, graph neighborhood, GraphRAG, Text2Cypher, and audit; keep cells short and ordered for narration.
3. Display generated Cypher before results and show the evidence IDs/source/time beside answers.
4. Include the crowdsourced-data disclaimer and precise “no declared marker in this snapshot” wording.
5. Add deterministic fallback cells/branches that are on the same code path and visibly labeled.

**Checkpoint C2:** notebook runs top-to-bottom on the integration laptop with no manual state hidden between cells.

### 4:00-5:15 - FG-012: end-to-end verification

1. Implement `scripts/smoke_test.py` to validate the fixture, connect only to `foodgraph`, verify expected counts/indexes, and execute the three canonical checks.
2. Add notebook structure/execution checks using the already-installed Jupyter tooling; do not add a test framework solely for notebook testing.
3. Restart the kernel, run all cells, then repeat with the model endpoint unavailable.
4. Inspect tracked notebook outputs for secrets, credentials, machine-specific paths, or oversized/noisy results before commit.

**Checkpoint C3:** complete test suite and offline smoke path pass against the final fixture digest.

### 5:15-7:00 - FG-013/FG-014: clean-clone rehearsal and release

1. Rebase/merge all accepted workstreams into `main`; no demo-only local patches are allowed.
2. On a second laptop, follow the documented setup, import twice, run smoke tests, and execute the notebook top-to-bottom.
3. Rehearse the timed speaking sequence, presenter handoff sentence, and every failure-playbook branch.
4. Freeze a release candidate/tag only after the team signs the shared gate.
5. Record exact commit, fixture digest, test results, runtime, and remaining limitations in the release/handoff note.

**Checkpoint C4:** any team laptop can take over the presentation using the same commit and fixture digest.

## Acceptance criteria

- [ ] The provenance query returns product/fact IDs, claim value, source URL, captured time, source field, source-community agent, and confidence for the canonical audit case; contributor identifiers are absent.
- [ ] The notebook is the only interactive surface and delegates logic to owned modules.
- [ ] A fresh kernel runs all cells in order with no hidden manual variables or network refresh.
- [ ] All three canonical questions produce the agreed evidence/result shapes.
- [ ] Generated Cypher is visible before rows, is marked read-only, and has passed the validator plus `EXPLAIN`.
- [ ] The evaluation visibly checks grounding, query safety/visibility, and provenance source/time.
- [ ] Endpoint/network failure activates a clearly labeled deterministic fallback without breaking the demo.
- [ ] The disclaimer is visible; no nutritional, allergy, safety, or medical certainty is claimed.
- [ ] A second laptop passes clean-clone setup, two imports with unchanged counts, smoke tests, and notebook execution.
- [ ] No secret, credential, `.env` content, machine-specific absolute path, or sensitive notebook output is tracked.

## Required checks

```bash
conda activate environment
python scripts/validate_fixture.py
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/smoke_test.py
python -m unittest discover -s tests -v
jupyter nbconvert --to notebook --execute notebooks/foodgraph_demo.ipynb --output /tmp/foodgraph_demo.executed.ipynb
git diff --check
git status --short
```

Run the same smoke/notebook path once with the model endpoint unavailable. Follow the secret-scan command in `docs/05_TEST_PLAN.md`; report only findings, never environment values. The temporary executed notebook is evidence for the check and is not committed.

## Handoff contract

Person 4 gives the whole team:

1. release-candidate commit/tag and fixture SHA-256;
2. exact setup/import/test/notebook commands proven on the second laptop;
3. test and three-row evaluation results;
4. timed presenter order and named slide/notebook section handoffs;
5. instructions to force every documented fallback;
6. known limitations and the exact disclaimer;
7. confirmation that tracked files and notebook outputs passed the secret check.

Changes after the release candidate require the owning contributor's focused PR and rerunning the complete `FG-014` gate. Person 4 may coordinate integration but may not silently patch another owner's module.

## Dependencies and fallback

- **Depends on:** Person 1 fixture/manifest; Person 2 graph/import/provenance schema; Person 3 retrieval/query result contracts; all three owners for `FG-014` fixes.
- **Blocks:** final release, presentation, and proof of reproducibility.
- **If an upstream PR is late:** complete the notebook against the agreed example result object, but do not declare C2/C4 until the real module passes.
- **If the internet or model endpoint fails:** run only the committed fixture and Person 3's labeled deterministic fallbacks.
- **If the presenter laptop fails:** switch to the second laptop already verified at C4 on the same commit/digest.
- **If notebook execution is unstable:** present the last clean, secret-checked output only as a backup while still running read-only canonical queries live; record the limitation rather than hiding it.
- **If time is short:** keep the three canonical questions, provenance, safety gate, and offline rehearsal; cut cosmetic narrative cells first.

## Presentation role

Open the demo with the three guarantees and disclaimer, then coordinate handoffs. At minute 6:15, show the product → fact → source/agent audit trail and explain confidence. At minute 7:30, show the three pass/fail checks and close with the system boundary. End each own segment with: **“That output is now the input contract for the next layer.”**
