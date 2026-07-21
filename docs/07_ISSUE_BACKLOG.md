# Issue backlog

Create one GitHub issue for each row using the task form. `P1`-`P4` are stable role IDs; replace them with GitHub assignees when the team is known.

## Milestones

- **M0 — Contracts locked:** Loop Spec, architecture, data contract, ownership, canonical questions, and commands agreed.
- **M1 — Vertical slices:** validated fixture, repeatable graph, vector retrieval, safe Text2Cypher, provenance.
- **M2 — Integrated demo:** one notebook answers CQ1-CQ3 offline and all automated checks pass.
- **M3 — Release:** clean-clone rehearsal, demo freeze, backup laptop, verified tag.

## Queue

| ID | Milestone | Owner | Task | Depends on | Acceptance |
|---|---|---|---|---|---|
| FG-001 | M1 | P1 | Acquire and curate 100-200 Open Food Facts products | M0 | reviewed selection covers CQ1-CQ3 and required missing-value cases; source fields retained; API work is read-only and the demo has no live-network dependency |
| FG-002 | M1 | P1 | Normalize fixture and freeze manifest/hash | FG-001 | deterministic `products.json` and manifest match `docs/03_DATA_CONTRACT.md`; stable IDs, source data, record count, and SHA-256 are recorded |
| FG-003 | M1 | P1 | Implement fixture validator and tests | FG-002 | `python scripts/validate_fixture.py` passes; corrupt hash, duplicate ID, invalid type, and missing provenance fail in `unittest`; P2 reproduces the same hash |
| FG-004 | M1 | P2 | Implement graph constraints, connection boundary, and indexes | M0 | schema applies to empty local `foodgraph`; uniqueness constraints and 768-dimensional `product_embedding` index match architecture; wrong database is rejected |
| FG-005 | M1 | P2 | Implement idempotent graph import and guarded local reset | FG-003, FG-004 | import succeeds twice with unchanged counts; mismatched fixture hash fails and only the typed-confirmation reset can clear local `foodgraph`; no raw record or credential is logged |
| FG-006 | M1 | P2 | Add canonical graph queries and graph tests | FG-005 | structural, provenance, count, constraint, and vector-index checks pass; expected row shapes for CQ1-CQ3 are documented for P3/P4 |
| FG-007 | M1 | P3 | Implement fixture-bound product embeddings and vector retrieval | FG-003, FG-004, FG-005 | committed vectors are finite, 768-dimensional, hash/model/code-set validated, and importable offline; index reaches `ONLINE`; CQ1 returns stable product IDs/scores; exact-prompt query-vector fallback is labeled |
| FG-008 | M1 | P3 | Implement graph expansion, grounding, and deterministic answer fallback | FG-006, FG-007 | CQ1 result includes only retrieved product/fact IDs and required evidence; missing values remain unknown; endpoint-off fallback renders current Neo4j rows |
| FG-009 | M1 | P3 | Implement guarded Text2Cypher | FG-004, FG-005 | CQ2 query is printed before execution; allowed query passes `EXPLAIN`; writes including Cypher 25 `INSERT`, comments, semicolons/multiple statements, `CALL`, clauses outside the allowlist, and out-of-schema access are rejected; reviewed fallback is labeled |
| FG-010 | M1 | P4 | Implement provenance query and evaluation | FG-003, FG-005 | CQ3 traverses `Product`/`Fact`/`Source`/`Agent` and returns claim, source URL/field, captured time, source-community agent, and confidence; contributor identifiers are excluded; missing evidence fails clearly |
| FG-011 | M2 | P4 | Integrate the final demo notebook | FG-006, FG-007, FG-008, FG-009, FG-010 | notebook runs top-to-bottom, exposes Cypher, answers CQ1-CQ3, shows provenance/fallback/disclaimer, and contains no business logic or secret-bearing output |
| FG-012 | M2 | P4 | Implement end-to-end smoke verification | FG-011 | `python scripts/smoke_test.py`, full `unittest`, and offline `nbconvert` pass against the final fixture; G0-G8 evidence is recorded |
| FG-013 | M3 | P4 | Run clean-clone and timed two-laptop rehearsal | FG-012 | G9 passes on a laptop that did not build the feature; backup laptop answers CQ1-CQ3; 8-10 minute presentation and fallback path are rehearsed |
| FG-014 | M3 | P4 + all | Freeze and verify the release candidate | FG-013 | all G0-G9 gates pass on one candidate SHA/fixture hash; each owner signs their gate; no local patches; exact commit is tagged `demo-v1` |

## Dependency and ownership rules

- Only issues with every dependency merged to `main` are unblocked.
- Work may start in parallel against accepted contracts, but dependent PRs wait to merge.
- Any post-lock change to data, schema, result shape, canonical question, or release contract gets a dedicated contract-change issue and is recorded in `docs/08_DECISIONS.md` before dependent code merges. FG-014 remains the final release gate, not a planning dependency.
- Each owner supplies implementation and evidence; the paired reviewer reruns the highest-risk acceptance check.
- FG-014 is a team gate led by P4: all owners stay available for their failed gate.

## Definition of ready and done

An issue is **ready** when its dependencies are merged, inputs and owned files are known, and acceptance can be run locally. It is **done** when the focused PR is approved and squash-merged, acceptance evidence is in the PR, standard tests pass, and the handoff names the next unblocked issue.
