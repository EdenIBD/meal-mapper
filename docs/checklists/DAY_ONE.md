# Day-one execution checklist

Target: a verified offline MVP in one working day. P4 keeps time and calls integration gates; issue IDs come from `docs/07_ISSUE_BACKLOG.md`.

## Schedule

| Time | P1 | P2 | P3 | P4 | Gate |
|---|---|---|---|---|---|
| 08:45-09:00 | clone/setup | clone/setup | clone/setup | clone/setup; open issue board | all on same `main` SHA |
| 09:00-09:15 | confirm data contract/CQ records | confirm graph contract | confirm query/guard contract | lock notebook/provenance contract | M0 locked; owners claim issues |
| 09:15-10:15 | FG-001 acquisition/curation | FG-004 schema/indexes | FG-007 embedding/retrieval skeleton | FG-010 provenance query/tests | draft PRs open by 10:15 |
| 10:15-10:30 | package early fixture handoff | review fixture shape | review schema/query names | dependency/status sync | blockers written in issues |
| 10:30-11:15 | FG-002 normalize/manifest/hash | finish FG-004 | continue FG-007 | finish FG-010 | fixture candidate frozen |
| 11:15-11:30 | review P2 | review P1 | review P4 | review P3 | first four PRs approved/repairing |
| 11:30-12:15 | FG-003 validator/tests | merge FG-004; prepare FG-005 | continue FG-007 against candidate fixture | build FG-011 notebook shell | fixture/unit checks green |
| 12:15-12:30 | cross-laptop fixture check | start FG-005 import | retrieval contract sync | integrate provenance cells | M1 status check |
| 12:30-13:00 | break/on-call | break/on-call | break/on-call | break/on-call | no unreviewed merges |
| 13:00-14:00 | review/support data failures | finish FG-005; start FG-006 | finish FG-007; start FG-008/009 | integrate graph/results into FG-011 | vector index `ONLINE` |
| 14:00-14:15 | run G1 on P1 | run G2-G4 on P2 | run G5-G6 on P3 | run G7 on P4 | hard failures assigned immediately |
| 14:15-15:15 | fix/review only | finish FG-006 | finish FG-008/009 | finish FG-011 | all M1 PRs merged |
| 15:15-15:45 | notebook peer review | clean local re-import | guard/grounding peer review | execute notebook; start FG-012 | M2 candidate selected |
| 15:45-16:15 | backup laptop setup | reviewer for failed graph gates | reviewer for failed RAG gates | finish FG-012; start FG-013 | G0-G9 run log opened |
| 16:15-16:45 | rehearse CQ1 | rehearse graph explanation/CQ2 | rehearse guard/fallback | drive timed CQ3/presentation | FG-013 passes |
| 16:45-17:15 | sign data gates | sign graph gates | sign RAG gates | feature freeze; run FG-014 | no feature work after 16:45 |
| 17:15-17:30 | final offline run | final offline run | final offline run | tag `demo-v1` after FG-014 | release or last-known-good decision |

Rows that start work before a listed dependency merges are draft-only against the locked contract or a checked-in test double. They may open draft pull requests but cannot merge until every backlog dependency is on `main`.

## Laptop readiness

On every laptop:

- [ ] Repository is at the announced candidate SHA with a clean worktree.
- [ ] Project environment installs from the committed definition.
- [ ] Neo4j is running locally with database name `foodgraph`; credentials are local and uncommitted.
- [ ] `python scripts/validate_fixture.py` passes with the announced fixture hash.
- [ ] Unit tests pass: `python -m unittest discover -s tests -v`.
- [ ] Import and `python scripts/smoke_test.py` pass.
- [ ] Network-off notebook execution and deterministic fallback pass.
- [ ] No `.env`, credentials, or secret-bearing executed notebook is tracked.

## Sync protocol

At 10:15, 12:15, 14:00, 15:45, and freeze, each owner reports only: merged PR, current gate, blocker, next issue. Blocked contributors review the dependency or help reproduce its failing check; they do not start unplanned features.

## Demo roles

- **P4 presenter:** opens with scope/disclaimer and drives the notebook.
- **P1 data witness:** explains snapshot, freshness, and crowdsourced-data limitations.
- **P2 graph witness:** explains schema, paths, idempotency, and vector index.
- **P3 assistant witness:** explains visible Cypher, read-only guard, grounding, and fallback.

The backup laptop is owned by someone other than the presenter and stays on the same candidate SHA.

## If a second or third day exists

- **Day 2:** repeat a clean clone on a different laptop, repair only reproducibility/usability defects, time the demo twice, and freeze the fixture.
- **Day 3:** presentation polish, one final offline rehearsal, release tag, and no schema/data/feature changes.

## Stop rules

- At 16:45, stop feature merges.
- At T-30, stop all non-gate changes.
- A failed G0-G9 or FG-014 gate means no new tag; repair through a reviewed PR or use the last fully verified commit.
- Never patch code, fixture, database, or credentials during the live presentation.
