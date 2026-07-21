# Loop Spec

- **Objective:** publish a reproducible FoodGraph knowledge-graph assistant that four contributors can build in parallel and demonstrate live from local Neo4j.
- **Success / stop condition:** on a fresh laptop, documented commands create the Python environment and `foodgraph` database, import the committed fixture plus its fixture-bound product embeddings, build a 768-dimensional vector index, and execute the final notebook top-to-bottom. The notebook answers the three canonical questions, prints generated Cypher before trust, and returns source plus time for supporting facts. Automated checks pass and the presentation can be delivered without internet.
- **Non-goals:** web application, mobile application, production deployment, live API dependency during the demo, exhaustive Open Food Facts coverage, medical/nutritional advice, recommendation engine, or generalized ontology framework.
- **Known facts:** four people; four laptops; local Neo4j; public GitHub repository; one-to-few-day deadline; Open Food Facts data; Anaconda/Jupyter workflow.
- **Open assumptions:** repository name `foodgraph-kg-assistant`; 100-200 curated products; one OpenAI-compatible course endpoint for embeddings/chat; the notebook is the only interactive surface.
- **Context to load:** course notebooks Parts 3, 6, 7, 8 and 13; Open Food Facts API v3 docs; `AGENTS.md`; architecture, data contract, roadmaps, and test plan in this repository.
- **Risk gates / approvals:** `.env` is never committed; API refresh is read-only; changes to public repository visibility, destructive database commands outside project database `foodgraph`, new external services, or scope expansion require team agreement.
- **Execution loop:** lock contracts; acquire and validate snapshot; create graph/import; implement retrieval; implement Text2Cypher guard; implement provenance; integrate notebook; run deterministic checks; rehearse offline demo; publish release.
- **Memory / run log:** issues and pull requests are the operational log. Decisions that change a contract are recorded in `docs/08_DECISIONS.md` before code depending on them merges.

## Verification matrix

| Requirement / risk | Check | Hard gate |
|---|---|---:|
| Same dataset on four laptops | fixture SHA-256 and validation script | Yes |
| Schema matches all code | schema contract test and Neo4j smoke query | Yes |
| Import can be rerun | import twice; node/edge counts unchanged | Yes |
| Vector search is usable | index ONLINE, dimensions 768, canonical query returns results | Yes |
| Generated Cypher is safe | read-only validator plus `EXPLAIN` before execution | Yes |
| Answers are grounded | returned product IDs/facts appear in retrieved context | Yes |
| Provenance is queryable | audit query returns source URL, captured time, source agent/field, confidence | Yes |
| Demo survives network failure | run from fixture; deterministic fallback for generation | Yes |
| Repository is safe to publish | secret scan and `.gitignore` check | Yes |
| Course deliverable is reproducible | clean-clone rehearsal on a second laptop | Yes |
