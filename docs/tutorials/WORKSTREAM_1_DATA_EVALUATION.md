# W1 — Data and evaluation contracts

## Purpose

Make every laptop reason over exactly the same evidence and make every result
measurable. This workstream owns the input contract, not Neo4j behavior.

## Concepts in simple language

The fixture is a frozen, small copy of Open Food Facts. The manifest is its
receipt: it records identity, size and SHA-256. If one byte changes, the hash
changes and validation stops. Product embeddings and benchmark expectations
also name that same hash, preventing accidental mixing of data versions.

The benchmark contains questions plus machine-checkable expectations. Exact
structured-query rows are stored as digests rather than hand-wavy screenshots.
Retrieval cases compare a vector candidate set with a graph-constrained result;
they do not claim that five examples represent the whole world.

## Owned files

- `data/fixtures/products.json`, `manifest.json`, embeddings and fallbacks;
- `src/foodgraph/data.py`;
- `data/evaluation/benchmark.json`;
- `src/foodgraph/evaluation.py` for loading and pure result aggregation;
- `scripts/validate_fixture.py`, `scripts/validate_artifacts.py`;
- data/evaluation unit tests and the generated reference report.

## Build sequence

1. Read `docs/03_DATA_CONTRACT.md`; list every required field and missing-value
   rule before editing data.
2. Validate stable product codes, UTC timestamps, source URLs, array types and
   removal of contributor identifiers.
3. Recompute the canonical fixture hash only when the reviewed fixture really
   changes; then regenerate every fixture-bound artifact together.
4. Keep the benchmark at 32 unique IDs across structured, unsafe, audit,
   retrieval and agent cases.
5. For exact query expectations, execute against the frozen graph, canonicalize
   JSON key order and store the SHA-256. Never adjust an expectation merely to
   hide an unexplained regression.
6. Render `docs/11_EVALUATION_REPORT.md` from the JSON result, not by hand.

## Verification

```bash
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python -m unittest tests.test_data tests.test_evaluation -v
python scripts/run_competition_evaluation.py
```

Expected evidence: 130 products, 768 embedding dimensions and 32 executed
benchmark cases. The current evaluator-v4 report is 32/32, including 5/5
hybrid retrieval anchors. Report it as a fixture-bound gate, not general model
accuracy.

## PR handoff

Include the fixture SHA-256, counts per case type, generated report diff and
all commands. State why each data change is necessary and which downstream
artifacts were regenerated.

## Questions a jury may ask

- Why is the dataset not statistically representative?
- Why are expected rows hashed?
- What happens if a teammate has a different fixture?
- Does extraction confidence mean the source fact is objectively true?

The correct theme is reproducibility and traceability, not dataset size.
