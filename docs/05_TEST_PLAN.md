# Test plan

## Purpose

Prove that the committed fixture, local Neo4j graph, assistant, provenance, and notebook behave identically enough on four laptops for an offline live demo. Failed hard gates block merge or release.

## Canonical demo questions

The curated fixture must support these exact intents without health or dietary recommendations:

1. **CQ1 — grounded GraphRAG:** find breakfast products similar to a chocolate-hazelnut spread with no declared palm-oil marker in this snapshot, then show allergens, brand, Nutri-Score, and evidence.
2. **CQ2 — Text2Cypher:** find brands with at least two products having Nutri-Score A or B and no declared palm-oil marker in this snapshot.
3. **CQ3 — provenance:** for one product/allergen claim, show how it is known and when it was captured, including source URL, source field, source-community agent, and confidence.

P1 records stable product IDs used by the notebook after the fixture is frozen. Tests assert IDs and graph facts, not generated prose.

## Verification matrix

| Gate | Owner | Where | Check | Pass condition |
|---|---|---|---|---|
| G0 repository safety | P4 | every laptop | `git status --short`; tracked-file review | expected files only; no `.env`, credential, or secret-bearing notebook output |
| G1 fixture | P1 | every laptop | `python scripts/validate_fixture.py` | schema, row count, IDs, provenance fields, canonical records, and committed SHA-256 pass |
| G2 import | P2 | P2 plus one clean laptop | run `python scripts/import_graph.py` twice | second run succeeds; node and relationship counts do not change |
| G3 graph schema | P2 | Neo4j `foodgraph` | `python scripts/smoke_test.py` | constraints exist; expected labels/relationships exist; counts match fixture |
| G4 vectors | P2/P3 | Neo4j `foodgraph` | validate/import committed embeddings, smoke test, then CQ1 | artifact hash/model/code set pass; vector index is `ONLINE`, dimension is 768, and CQ1 returns expected fixture IDs offline |
| G5 Text2Cypher safety | P3 | unit tests | `python -m unittest discover -s tests -v` | read-only queries accepted; write clauses, multi-statements, comments, and `CALL` rejected; accepted query passes `EXPLAIN` |
| G6 grounding | P3/P4 | unit tests and notebook | CQ1-CQ3 | every factual claim maps to returned IDs/facts; generated Cypher is displayed before execution |
| G7 provenance | P4 | graph/notebook | CQ3 | source URL, captured time, agent/source and confidence are queryable and displayed |
| G8 offline notebook | P4 | demo laptop | execute notebook with network disabled | runs top-to-bottom from fixture; deterministic fallback works; no stale error outputs |
| G9 reproducibility | P4 | a laptop that did not build the feature | clean-clone rehearsal | documented setup, import, smoke test, and notebook execution all pass |

G0-G9 are hard release gates.

## Standard commands

From the repository root, with the project environment active and local Neo4j `foodgraph` running:

```bash
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python -m unittest discover -s tests -v
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python scripts/smoke_test.py
jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-executed.ipynb \
  --ExecutePreprocessor.timeout=300

FOODGRAPH_OFFLINE=1 jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-offline.ipynb \
  --ExecutePreprocessor.timeout=300
```

The executed notebook is a temporary verification artifact and must not be committed. Credentials remain in the local environment; commands and logs must not print them.

## Test responsibilities

- **P1 / FG-001..003:** malformed rows, missing stable IDs, duplicate IDs, missing provenance, hash mismatch, and fixture support for CQ1-CQ3.
- **P2 / FG-004..006:** constraints, relationship endpoints, import idempotency, exact counts, index name/status/dimension, and canonical graph queries.
- **P3 / FG-007..009:** embeddings/retrieval, empty results, grounding, Cypher allow/deny cases, `EXPLAIN`, and offline fallback.
- **P4 / FG-010..014:** provenance traversal, notebook order and outputs, end-to-end smoke test, disclaimer, clean-clone run, secret/tracked-file review, and release gate.

Unit tests must not require the internet. Tests that require Neo4j are clearly marked by their setup message and run against only the local `foodgraph` database.

## Public-repository secret check

Run this from the repository root before every release. It checks tracked files only; `.env.example` is explicitly excluded.

```bash
test "$(git ls-files '.env*')" = ".env.example"
if git grep -nE '(sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,})' -- ':(exclude).env.example'; then
  echo "possible committed secret" >&2
  exit 1
fi
```

If `gitleaks` is available, run `gitleaks git --redact` as an additional check. Never paste a detected value into an issue or pull request.

## Pull-request gate

The author runs targeted checks; the reviewer verifies the evidence and reruns the highest-risk check. Import, schema, fixture, guard, and notebook pull requests cannot merge on screenshots or “works on my machine” alone. Record command, result, laptop owner, and fixture hash in the PR.

## Release and demo freeze

- **T-90 minutes:** feature freeze. Only fixes for a failed G0-G9 gate may merge.
- **T-60:** create the release-candidate commit and run G0-G9 on the demo laptop with network disabled.
- **T-30:** repeat CQ1-CQ3 on a backup laptop; keep the committed fixture and environment instructions available locally.
- **T-15:** stop all edits and pulls. Restart the notebook kernel, verify Neo4j is running, and open the notebook at the first cell.
- **T+0:** complete FG-014 and tag the verified commit `demo-v1` only after the rehearsal passes.

If a hard gate fails after T-30, use the last fully verified commit. Do not patch live on stage.
