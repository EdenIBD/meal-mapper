# Loop Spec

- **Objective:** publish a reproducible FoodGraph assistant over two provenance-bound
  subgraphs—Open Food Facts products and Wikibooks Cookbook recipes—with a bounded
  Evidence Agent and hybrid lexical/semantic/graph retrieval that four contributors
  can reconstruct and demonstrate from local Neo4j.
- **Success / stop condition:** on a fresh laptop, documented commands create the Python environment and `foodgraph` database, import both committed fixtures plus product vectors, validate their hashes/counts and cross-graph bridge, execute the notebook offline, and launch the local Evidence Workbench. Both surfaces demonstrate hybrid product retrieval, ranked Wikibooks search, a visible Wikibooks→ingredient→product→source path, safe Cypher, provenance, search→audit tool composition, query repair and a deterministic tool-evidence record. Unit/contract tests, Neo4j smoke, retrieval/unsafe-query/audit/replay-agent benchmark gates and browser checks pass.
- **Non-goals:** mobile application, production or cloud deployment, mandatory live API/model dependency, exhaustive Open Food Facts coverage, write-capable tools, multi-agent system, persistent memory, medical/nutritional advice, recommendation engine, generalized ontology, or a voice-provider integration in this core hardening pass.
- **Known facts:** four people; four laptops; local Neo4j; private GitHub repository shared only with collaborators; one-to-few-day deadline; Open Food Facts data; Anaconda/Jupyter workflow.
- **Open assumptions:** the notebook remains the reproducibility baseline and the local web workbench is the primary presentation surface; "fine tuning" means benchmark-driven calibration of retrieval fields, matcher policy, candidate depth and fusion weights—not model training.
- **Context to load:** course notebooks Parts 3, 6, 7, 8 and 13; Open Food Facts API v3 docs; `AGENTS.md`; architecture, data contract, roadmaps, and test plan in this repository.
- **Risk gates / approvals:** `.env` is never committed; API refresh is read-only; changes to repository visibility, destructive database commands outside project database `foodgraph`, new external services, or scope expansion require team agreement.
- **Execution loop:** lock contracts; validate snapshot; project graph; implement retrieval/query/provenance; expose three trusted tools; enforce the evidence gate; benchmark; integrate notebook/deck; run preflight; rehearse on a second laptop; publish release.
- **Memory / run log:** issues and pull requests are the operational log. Decisions that change a contract are recorded in `docs/08_DECISIONS.md` before code depending on them merges.

## Verification matrix

| Requirement / risk | Check | Hard gate |
|---|---|---:|
| Same dataset on four laptops | fixture SHA-256 and validation script | Yes |
| Schema matches all code | schema contract test and Neo4j smoke query | Yes |
| Import can be rerun | import twice; node/edge counts unchanged | Yes |
| Vector search is usable | index ONLINE, dimensions 768, canonical query returns results | Yes |
| Generated Cypher is safe | read-only validator plus `EXPLAIN` before execution | Yes |
| Agent output is grounded | final prose is rendered deterministically from associated audited product/fact/source tuples; free-form model prose is never certified | Yes |
| Provenance is queryable | audit query returns source URL, captured time, source agent/field, confidence | Yes |
| Demo survives network failure | run from fixture; deterministic fallback for generation | Yes |
| Private repository is safe to share with collaborators | secret scan and `.gitignore` check | Yes |
| Course deliverable is reproducible | clean-clone rehearsal on a second laptop | Yes |
