# Person 2 - Graph

## Mission

Turn the validated fixture into a minimal, queryable, and repeatable Neo4j graph. The result is complete when importing the same fixture twice into local database `foodgraph` leaves node and relationship counts unchanged and all required indexes are online.

- **Issues:** `FG-004` through `FG-006`
- **Branch prefix:** `graph/`
- **Primary handoff:** imported graph and query contract to Persons 3 and 4
- **Scope limit:** only labels, relationships, constraints, and indexes required by the canonical questions and provenance traversal

## Ownership

| Owns | Proposed path |
|---|---|
| Neo4j connection and schema operations | `src/foodgraph/graph.py` |
| Idempotent import CLI | `scripts/import_graph.py` |
| Explicit local-demo reset CLI | `scripts/reset_graph.py` |
| Constraints, indexes, and canonical structural queries | `cypher/schema.cypher`, `cypher/demo_queries.cypher` |
| Graph import/schema checks | `tests/test_graph.py` |

Person 2 does not edit the fixture, normalization, embeddings/retrieval, Text2Cypher guard, audit evaluation, or notebook. Person 3 alone may write the contracted `Product.embedding` property; this workstream owns the vector index definition but not embedding generation.

## Inputs and contracts

- Consume only a fixture that passes `python scripts/validate_fixture.py`; record its manifest digest in the import output.
- Follow `docs/02_ARCHITECTURE.md` for labels, relationships, property names, stable keys, and the reified `Fact` → `Source`/`Agent` provenance pattern.
- Follow `docs/03_DATA_CONTRACT.md` for mappings and null semantics. Importing “unknown” must not create a false negative relationship or property.
- Use `MERGE` on documented stable keys, set mutable properties explicitly, and keep all writes inside database `foodgraph`.
- Create uniqueness constraints before import. Create the 768-dimensional product vector index required by the Loop Spec and wait/report its state; Person 3 populates embeddings.
- `src/foodgraph/graph.py` is the single connection/config boundary. It reads only `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, and `NEO4J_DATABASE`; it never logs values. Reject a configured database other than `foodgraph` in project scripts.
- Import must be safe to rerun. It must not clear the database automatically. If the stored fixture hash differs, it fails and points to `scripts/reset_graph.py --database foodgraph --confirm-delete-demo-data`; that command may delete only this local project graph after typed confirmation.

## One-day execution plan

### 0:00-0:30 - Contract lock

1. Confirm the schema and fixture mapping with Person 1 using one representative record.
2. Confirm with Person 3 the embedding property name and vector index name/dimension.
3. Confirm with Person 4 the exact provenance traversal needed by the audit question.

**Checkpoint C0:** publish the agreed label/relationship/property table in the shared contract; downstream code may now rely on it.

### 0:30-2:00 - FG-004: constraints and schema

1. Implement the small schema in `schema.cypher`; do not add ontology elements without a canonical-query use.
2. Add uniqueness constraints for stable entity keys and indexes required by structural lookup.
3. Define the 768-dimensional vector index on the agreed product label/property.
4. Implement connection setup that explicitly targets `foodgraph` and closes sessions/drivers.

**Checkpoint C1:** constraints/index definitions apply successfully to an empty local `foodgraph` database.

### 2:00-4:15 - FG-005: idempotent import

1. Fail fast if fixture validation fails or the database name is wrong.
2. Import products and shared entities with parameterized Cypher and bounded batches.
3. Import core relationships and reified evidence nodes with `Source` and source-community `Agent` links; preserve `last_editor` only as product-level metadata.
4. Run the complete import twice and compare per-label/per-relationship counts and representative properties.
5. Surface concise errors without printing credentials or full raw records.

**Checkpoint C2:** give Persons 3 and 4 the import command, count summary, fixture digest, and a known product ID for smoke tests.

### 4:15-5:45 - FG-006: query and graph checks

1. Add the minimal parameterized structural queries needed by the canonical questions and one product-neighborhood view.
2. Verify provenance paths, null handling, “no declared palm oil” semantics, and duplicate-free results.
3. Add `unittest` integration checks that skip with a clear message only when local Neo4j is unavailable.
4. Confirm constraints exist and the vector index has the contracted dimension; record whether it is `ONLINE` before and after Person 3 populates embeddings.

### 5:45-7:00 - Integration and speaking rehearsal

1. Rebase onto integrated `main`, import the merged fixture twice, and rerun graph checks.
2. Pair with Person 3 on one vector/traversal query and Person 4 on one audit traversal.
3. Prepare a 45-second explanation of why graph relationships are used instead of prompt-only text.

**Checkpoint C3:** `FG-004..006` pass on a second laptop, with unchanged counts after the second import.

## Acceptance criteria

- [ ] Every schema element maps to a documented field and a canonical demo requirement.
- [ ] Constraints, lookup indexes, and the 768-dimensional vector index are created reproducibly.
- [ ] Import refuses an invalid fixture and explicitly targets only database `foodgraph`.
- [ ] Importing the same fixture twice leaves per-label and per-relationship counts unchanged.
- [ ] Representative product neighborhoods contain the expected brand/category/ingredient/allergen/label/additive and evidence paths.
- [ ] The audit traversal reaches source URL, captured time, source agent/field, optional product-level last editor, and confidence without attributing a field to the last editor.
- [ ] All queries are parameterized; no credential value or complete raw record is logged.
- [ ] Persons 3 and 4 can use the merged graph without changing graph-owned files.

## Required checks

```bash
conda activate environment
python scripts/validate_fixture.py
python scripts/import_graph.py
python scripts/import_graph.py
python -m unittest tests.test_graph -v
python -m unittest discover -s tests -v
git diff --check
git status --short
```

Record the node/relationship count summaries after both imports and the vector-index state. Do not paste `.env` contents or connection values into issues or PRs.

## Handoff contract

Person 2 gives Persons 3 and 4:

1. merged commit SHA and imported fixture digest;
2. exact label, relationship, property, constraint, and index names;
3. import command and counts from both idempotency runs;
4. one known product ID plus parameterized neighborhood and audit queries;
5. vector property/index name, dimension `768`, and current index state;
6. any incomplete mapping or null-semantics limitation.

Downstream workstreams may run read-only queries. Person 3 may update only the contracted embedding property. Schema/mapping changes require a dedicated contract-change issue, contract documentation first, and rerunning import plus all downstream checks; `FG-014` remains the release gate.

## Dependencies and fallback

- **Depends on:** Person 1 candidate fixture, architecture/data-contract freeze, and a running local Neo4j `foodgraph` database.
- **Blocks:** hybrid retrieval, safe Text2Cypher `EXPLAIN`, provenance evaluation, and the final notebook.
- **If the final fixture is late:** develop against Person 1's representative record, but rerun all checks on the final digest before merge.
- **If APOC or optional plugins are absent:** use plain parameterized Cypher; the project must not require an unplanned plugin.
- **If the vector index is not online:** keep structural queries usable, report the state, and coordinate with Person 3; do not redefine the schema ad hoc.
- **If credentials/config fail:** report only which required key is missing and fix local `.env`; never commit or paste its values.

## Presentation role

At minute 1:30, show one product neighborhood and the minimal schema. Explain how shared ingredient/category/allergen nodes enable traversal and how `Fact` links preserve evidence. End with: **“That output is now the input contract for the next layer.”**
