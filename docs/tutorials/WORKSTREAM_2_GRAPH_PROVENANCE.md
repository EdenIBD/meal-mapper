# W2 — Graph, vectors and provenance

## Purpose

Project the frozen evidence into Neo4j so useful relationships are queryable
and every important claim can be traced to its source.

## Concepts in simple language

`Product` connects directly to brands, categories, ingredients, allergens,
additives and labels for readable queries. Important statements are also
represented as `Fact` nodes. A fact connects to `Source` and `Agent`, which is
why “how do we know this?” is an ordinary traversal instead of prompt text.

`MERGE` plus uniqueness constraints make import idempotent: running it twice
does not duplicate the graph. Graph metadata stores the fixture hash and
refuses to mix snapshots. A 768-dimensional vector index lives on `Product`.

## Owned files

- `cypher/schema.cypher`, `cypher/demo_queries.cypher`;
- `src/foodgraph/graph.py`;
- graph/import/reset/embedding-import/smoke scripts;
- graph unit tests.

## Build sequence

1. Create only the dedicated local database `foodgraph`.
2. Create named uniqueness constraints for every stable identity and the
   `product_embedding` cosine vector index.
3. Convert each fixture record to a deterministic graph projection. Create
   direct product relationships and one canonical fact ID per evidence claim.
4. Attach every fact to its source and source-community agent.
5. Store graph metadata containing the fixture hash; fail before writes on a
   conflicting hash.
6. Import the graph twice and compare exact node/relationship counts.
7. Validate all committed vectors before the first vector write, import them,
   then wait for the index to be `ONLINE`.
8. Prove one allergen fact reaches URL, capture time, source field and
   extraction confidence.

## Verification

```bash
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python scripts/smoke_test.py
python -m unittest tests.test_graph tests.test_audit -v
```

The reset command is deliberately separate and guarded. Use it only for the
local demo database and only when the team has accepted a new fixture.

## PR handoff

Record Neo4j version/edition, fixture hash, index status, counts from both
imports and one provenance result. Never include the password or `.env`.

## Questions a jury may ask

- Why have both direct relationships and reified facts?
- How is idempotency proven?
- Why is a vector index still part of a knowledge-graph project?
- What is the semantic difference between no declaration and absence?
