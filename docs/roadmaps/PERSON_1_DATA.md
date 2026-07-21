# Person 1 - Data

## Mission

Produce the small, deterministic Open Food Facts fixture that every other workstream consumes. The result is complete when a clean clone can validate the committed files offline and obtain the same SHA-256 on every laptop.

- **Issues:** `FG-001` through `FG-003`
- **Branch prefix:** `data/`
- **Primary handoff:** validated fixture to Person 2
- **Scope limit:** 100-200 deliberately curated products; no bulk dump pipeline and no live API dependency in the demo

## Ownership

| Owns | Proposed path |
|---|---|
| Optional, read-only API acquisition | `scripts/fetch_products.py` |
| Normalization and contract validation | `src/foodgraph/data.py` |
| Deterministic validator CLI | `scripts/validate_fixture.py` |
| Committed demo data | `data/fixtures/products.json` |
| Snapshot metadata and digest | `data/fixtures/manifest.json` |
| Data checks | `tests/test_fixture.py` |

Person 1 may read all repository files but does not change graph import, retrieval, Cypher guard, audit code, or the final notebook. Contract changes get a dedicated issue and must be recorded in `docs/03_DATA_CONTRACT.md` plus `docs/08_DECISIONS.md` before dependent code changes. `FG-014` is reserved for the final release gate.

## Inputs and contracts

- `docs/03_DATA_CONTRACT.md` is authoritative for field names, types, nullability, normalization, stable IDs, and provenance fields.
- `docs/02_ARCHITECTURE.md` is authoritative for the entities and relationships the fixture must support.
- The fixture uses the JSON structure defined by the data contract. Product order and nested list order must be deterministic so serializing the same records gives the same digest.
- `manifest.json` must contain at least schema version, record count, capture time, source attribution/URLs, and the SHA-256 of `products.json` as defined by the data contract.
- Every product must retain its Open Food Facts identifier and source URL. Evidence fields needed for `Fact`, `Source`, and `Agent` must not be discarded during normalization.
- Missing or unknown data remains explicit; it must never be converted into a claim of absence. In particular, “no declared palm oil” is not “palm-oil free.”
- Raw responses stay under ignored `data/raw/`; only reviewed, normalized fixtures are committed. API refresh is optional and read-only.

## One-day execution plan

### 0:00-0:30 - Contract lock

1. Confirm the canonical questions in `README.md` and the required fields in the data contract.
2. Agree with Person 2 on the exact fixture-to-import boundary; exchange one representative normalized record.
3. Create `data/fg-001-curated-snapshot` from current `main`.

**Checkpoint C0:** Person 2 confirms the sample record is importable; no one invents private fields after this point.

### 0:30-2:30 - FG-001: acquire and curate

1. Implement `fetch_products.py --help` and an explicit-output refresh command; it must never overwrite the committed fixture implicitly.
2. Select 100-200 products that exercise brands, categories, ingredients, allergens, labels, additives, Nutri-Score, palm-oil markers, and missing values needed by the canonical questions.
3. Preserve attribution and capture metadata. Save raw responses only in the ignored raw directory.
4. Review the selection for useful positive and negative cases; do not optimize for dataset size.

**Checkpoint C1:** curated raw set and selection note are ready; network access is no longer required for the remaining work.

### 2:30-4:30 - FG-002: normalize and freeze

1. Normalize IDs, names, tags, source fields, timestamps, and optional values exactly once in `src/foodgraph/data.py`.
2. Deduplicate products and nested values using the stable keys in the data contract.
3. Serialize deterministically to `products.json` and write the matching manifest and digest.
4. Manually inspect at least five representative products, including one incomplete record and all records used in the demo.

**Checkpoint C2:** send Person 2 the candidate fixture commit and digest; send Person 3 the exact text fields available for embedding.

### 4:30-6:00 - FG-003: validate and test

1. Make `validate_fixture.py` check JSON shape, required types, unique stable IDs, provenance completeness, record count, deterministic ordering, and manifest digest.
2. Add standard-library `unittest` coverage for a valid fixture plus corrupt digest, duplicate ID, missing provenance, and invalid type failures.
3. Run the validator from a clean process twice and confirm identical output.
4. Open focused PRs according to the Git workflow; rebase before final handoff.

### 6:00-7:00 - Integration and speaking rehearsal

1. Validate the fixture from current integrated `main`, not only the feature branch.
2. Pair with Person 2 while the idempotent import runs twice.
3. Prepare the 30-second dataset explanation and one sentence about crowdsourced-data limits.

**Checkpoint C3:** `FG-001..003` satisfy their acceptance checks and the merged fixture digest is posted in the handoff notes.

## Acceptance criteria

- [ ] The committed fixture contains 100-200 unique products and supports all three canonical demo questions.
- [ ] Validation succeeds without network access and fails non-zero for an invalid fixture or digest.
- [ ] The manifest digest matches `products.json` on every laptop.
- [ ] Required product, graph, and evidence fields conform to `docs/03_DATA_CONTRACT.md`.
- [ ] Product IDs, source URLs, capture time, source field/source agent, and confidence inputs needed for audit remain traceable; contributor identifiers are excluded.
- [ ] Empty and unknown values are represented as specified, never silently asserted as false.
- [ ] Raw API data, `.env`, credentials, tokens, and secrets are absent from the commit.
- [ ] Person 2 successfully imports the handed-off fixture without a private patch.

## Required checks

```bash
conda activate environment
python scripts/fetch_products.py --help
python scripts/validate_fixture.py
python -m unittest tests.test_fixture -v
git diff --check
git status --short
```

Before handoff, run a repository secret scan using the command specified in `docs/05_TEST_PLAN.md`; report only findings or “no findings,” never environment values.

## Handoff contract

Person 1 gives Person 2 and the integration owner:

1. the merged commit SHA;
2. fixture and manifest paths;
3. record count, schema version, and SHA-256;
4. exact validation commands and their result;
5. known missing fields or coverage limitations;
6. the IDs of products used by the three canonical questions.

Person 2 may treat the fixture as immutable for the demo release. Any post-handoff field or semantic change requires a manifest/schema-version update, a decision-log entry if the contract changes, and notification to Persons 2-4.

## Dependencies and fallback

- **Depends on:** frozen data/architecture contracts and optional network access only during refresh.
- **Blocks:** graph import, representative retrieval evaluation, and provenance checks.
- **If the API is unavailable:** use the already committed/candidate raw sample and complete normalization; never block the demo on refresh.
- **If 100 products cannot be curated in time:** use the smallest set that covers every canonical question and edge case, document the lower count, and request team approval because it changes an open assumption.
- **If a field is inconsistent:** preserve the raw source field, normalize to the documented nullable form, and record the limitation; do not guess.

## Presentation role

At minute 1:00, show `manifest.json`, state the product count, capture time, source attribution, validation result, and fixture digest. Explain in one sentence that the same committed evidence runs on all four laptops, then hand off with: **“That output is now the input contract for the next layer.”**
