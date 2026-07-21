# Decision log

## D-001 - Theme

- **Status:** accepted
- **Decision:** build FoodGraph using a curated Open Food Facts snapshot.
- **Reason:** strong vector-plus-traversal story, clear provenance fields, understandable live demo, and feasible parallel work for four people.

## D-002 - Demo surface

- **Status:** accepted
- **Decision:** use one Jupyter notebook; do not build a separate frontend.
- **Reason:** the assignment evaluates knowledge-graph decisions, not UI engineering, and the deadline is short.

## D-003 - Local-first data

- **Status:** accepted
- **Decision:** commit a validated data snapshot and treat live API refresh as optional.
- **Reason:** all four laptops and the presentation must produce identical results without relying on network availability or API rate limits.

## D-004 - Provenance model

- **Status:** accepted
- **Decision:** retain core product relationships for querying and reify evidence-bearing claims as `Fact` nodes connected to `Source` and `Agent`.
- **Reason:** graph queries stay readable while "how do we know this?" remains a traversal.

## D-005 - Product disclaimer

- **Status:** accepted
- **Decision:** describe results as exploration of crowdsourced label data, not dietary, allergy, or medical advice.
- **Reason:** Open Food Facts explicitly warns that records may be incomplete or inaccurate.

## D-006 - Frozen dataset and embeddings

- **Status:** accepted
- **Decision:** freeze 130 normalized products as snapshot `off-20260721-e383affaf5f5`, identified by SHA-256 `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a`, and commit one 768-dimensional `nomic-embed-text` vector per product.
- **Reason:** the graph, vector index, notebook, and reviewed fallbacks must resolve to exactly the same records on every laptop and remain usable without the network.

## D-007 - Narrow Text2Cypher execution

- **Status:** accepted
- **Decision:** use `gemma3:4b` as the fast live query model; print generated Cypher, validate a narrow read-only subset, require a literal `LIMIT`, run `EXPLAIN`, then execute through a read transaction. If generation or validation fails for the exact canonical question, use the fixture-bound reviewed query from `fallbacks.json` and label the reason.
- **Reason:** a visible rejection and reviewed fallback make the live demo dependable without hiding model failure or treating generated code as trusted.

## D-008 - Initial integration delivery

- **Status:** accepted for bootstrap only
- **Decision:** the first complete vertical slice may be merged through one integration pull request after CI and independent review because contributor GitHub accounts and ownership have not yet been assigned. Subsequent team work follows one issue/branch/pull request per owner.
- **Reason:** this produces a runnable baseline in the one-day window while preserving the four-person workflow for rehearsal fixes and later changes.
