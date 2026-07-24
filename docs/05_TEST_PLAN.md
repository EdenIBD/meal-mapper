# Test plan

## Purpose

Prove that the committed fixture, local Neo4j graph, assistant, provenance, Workbench and notebook behave identically enough on four laptops for an offline live demo. Failed hard gates block merge or release.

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
| G10 evidence agent | P3/P4 | unit tests and notebook | both committed replays | required tool order, repair, step budget and certificate pass |
| G11 competition benchmark | P1/P4 | local `foodgraph` | `python scripts/run_competition_evaluation.py` | 32 cases execute honestly; generated Cypher is never replaced by the oracle; scoped category scores, execution mode, benchmark/evaluator hashes and every failure reason/anchor condition are published |
| G12 Workbench | P3/P4 | local API + browser | typecheck/build, four executable workspaces, measured Evaluation page, bounded conversation follow-ups, desktop/mobile and console check | production build passes; Ground, Query, authenticated direct Audit and Agent use the real local API; Audit covers idle, verified, all typed withheld reasons, malformed target and technical-error states; Evaluation exposes the fixture-matched versioned report and its failures; source/allergen/comparison follow-ups and New conversation pass; no unexpected browser errors or horizontal overflow |
| G13 Recipe Studio | P1/P2/P4 | fixture, Neo4j, API and browser | recipe validation/import, exact nutrition/scaling/substitution/conflict tests, both API routes and 1280/768/375 px UI checks | recipe bundle is fixture-bound; import is idempotent; existing product/fact counts remain 130/7,490; missing nutrition stays null; roadmap, product images, graph, sources and boundary warnings render without overlap or page overflow |
| G14 Two-graph hybrid retrieval | P1/P2/P3/P4 | fixtures, Neo4j, notebook, API and browser | import twice; verify Wikibooks hash/counts; run product hybrid anchors and ranked recipe/cross-graph path checks | both subgraphs match committed snapshots; lexical/vector indexes are online; every returned bridge exposes channel/method/score/review state; notebook and UI show both sources and one complete Wikibooks→OFF path |

G0-G10 and G12-G13 are hard release gates. G11 is a measured live-model quality
gate: it may fail the command while still producing the report, and release
notes must preserve that score rather than claim 32/32.

## Standard commands

From the repository root, with the project environment active and local Neo4j `foodgraph` running:

```bash
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python -m pytest -q
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python scripts/smoke_test.py
python scripts/run_competition_evaluation.py
cd frontend && npm install && npm run typecheck && npm run build && npm run check:react && cd ..
python scripts/run_web_demo.py
jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-executed.ipynb \
  --ExecutePreprocessor.timeout=300

FOODGRAPH_OFFLINE=1 jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-offline.ipynb \
  --ExecutePreprocessor.timeout=300
```

The executed notebook is a temporary verification artifact and must not be committed. Credentials remain in the local environment; commands and logs must not print them.

For the same non-destructive sequence in one command:

```bash
python scripts/preflight.py --include-notebook
```

## Test responsibilities

- **P1 / FG-001..003:** malformed rows, missing stable IDs, duplicate IDs, missing provenance, hash mismatch, and fixture support for CQ1-CQ3.
- **P2 / FG-004..006:** constraints, relationship endpoints, import idempotency, exact counts, index name/status/dimension, and canonical graph queries.
- **P3 / FG-007..009:** embeddings/retrieval, empty results, grounding, Cypher allow/deny cases, `EXPLAIN`, offline fallback, bounded sessions and contextual follow-up resolution.
- **P4 / FG-010..014:** provenance traversal, Workbench/notebook order and outputs, end-to-end smoke test, disclaimer, clean-clone run, secret/tracked-file review, and release gate.

### Evidence & Audit contract checks

- Unauthenticated `POST /api/audit` returns `401`; an approved local account can run it.
- A verified response contains the fact, source, capture time, confidence and reviewed, parameterized read-only traversal metadata.
- Snapshot absence is a typed `200` withheld response with one of `product_not_found`, `allergen_not_declared` or `provenance_missing`; it contains no internal Neo4j detail and never states physical absence.
- Malformed product/allergen input remains `422`; unexpected infrastructure failures use safe generic error wording.
- Activity history persists only the safe target, outcome status and public reason code.
- **Recipe Studio / FG-015:** recipe fixture validation, product mapping,
  deterministic nutrition, import isolation, API and responsive browser flow.

Unit tests must not require the internet. Tests that require Neo4j are clearly marked by their setup message and run against only the local `foodgraph` database.

## Collaborator-repository secret check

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
- **T-15:** stop all edits and pulls. Restart the Workbench, verify Neo4j is running, open Ground, and keep the notebook at its first cell as backup.
- **T+0:** complete FG-014 and tag the verified commit `demo-v1` only after the rehearsal passes.

If a hard gate fails after T-30, use the last fully verified commit. Do not patch live on stage.
