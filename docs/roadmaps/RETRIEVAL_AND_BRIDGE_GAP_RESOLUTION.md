# Retrieval and bridge gap resolution

Status: implemented and verified on 24 July 2026.

## Recipe bridge

- Parser cleanup, compound-tag preference and reviewed aliases are active in
  matcher v3 / extractor v4.
- The committed snapshot and local Neo4j agree: 2,596 ingredient occurrences,
  1,589 linked occurrences, 317/320 linked recipes and 303/733 linked concepts.
- Product-backed coverage remains exactly 1,589/2,596 occurrences and 303/733
  concepts. It is not inflated by the taxonomy work.
- The explicit Open Food Facts taxonomy extension resolves another 773
  occurrences and 232 concepts through `MATCHES_OFF_TAXON`. Combined vocabulary
  resolution is 2,362/2,596 occurrences (91.0%) and 535/733 concepts; 234
  occurrences and 198 concepts remain unresolved. All 320 recipes have at least
  one vocabulary resolution.
- Extension nodes are visibly marked `extension=true`,
  `product_observed=false`; they do not create product candidates or
  `Product→CONTAINS` evidence.
- `scripts/suggest_recipe_aliases.py` implements the optional embedding-assisted
  curation pass as an offline, human-review-only artifact. It does not add
  runtime matching and does not auto-promote aliases.
- A local diagnostic run found 430 unique unmatched names and ranked the 100
  most frequent against all 405 available English ingredient tags. Inspection
  of the highest-frequency suggestions confirmed the fixture-vocabulary
  ceiling and unsafe false friends, so no alias was promoted. The disposable
  candidate output is intentionally not a runtime or committed source of truth;
  the command is reproducible when a local embedding endpoint is available.

## Retrieval

- Evaluator v4 records vector and hybrid anchor rank plus raw semantic, lexical
  and combined scores.
- Runtime and evaluator execute the same shared hybrid Cypher/helper. The live
  surface keeps its top-five result limit, while the benchmark uses its declared
  top-k and a reserved graph/lexical discovery slot; those caller policies are
  intentionally reported as distinct rather than claimed to be identical.
- Nomic inputs now use `search_query:` for questions and `search_document:` for
  product documents on every generation/runtime path. The committed product
  and canonical fallback embeddings were regenerated and re-imported.
- Humanized tag lines were measured separately and rejected: they reduced the
  benchmark from 31/32 to 30/32 and pushed R01/R05 farther down the vector
  ranking. Raw contract tags remain in `embedding_text`.
- The final benchmark is 32/32. R05 remains outside the vector diagnostic depth
  but is recovered honestly at hybrid rank 10 by lexical plus graph-category
  evidence; the report no longer presents this as a vector-search success.

## Acceptance evidence

- `docs/11_EVALUATION_REPORT.md` and `evaluation/reference_results.json`
  contain the current live-model run and evaluator source hash.
- `data/fixtures/product_embeddings.json` and
  `data/fixtures/fallbacks.json` contain the reviewed Nomic-prefixed artifacts.
- Focused retrieval/evaluation/API tests, the full suite, artifact validation,
  frontend build and browser checks are required before final handoff.
