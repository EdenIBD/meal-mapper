# FoodGraph KG Assistant

A grounded, queryable, auditable knowledge-graph assistant built from a small, validated snapshot of [Open Food Facts](https://openfoodfacts.github.io/openfoodfacts-server/api/).

The project is designed for four contributors working from four laptops and for a complete, reproducible live demonstration in Jupyter.

## What the demo proves

Given a plain-language product request, FoodGraph can:

1. use vector search to find semantically relevant products;
2. traverse ingredients, allergens, additives, labels, brands, categories, and provenance;
3. answer only from the retrieved subgraph;
4. generate and display a read-only Cypher query for a structured question;
5. answer "How do we know this?" with source, source agent, captured time, and extraction confidence.

FoodGraph explores crowdsourced label data. It is not dietary, allergy, or medical advice; users must verify the physical product label.

## Current status

The functional integration build is complete on the primary laptop: the committed
fixture validates, graph import is idempotent, all products have offline embeddings,
and the notebook passes both live-model and forced-offline execution. The remaining
release gate is the documented clean-clone rehearsal on another team laptop.

## Team workstreams

| Workstream | Responsibility | Roadmap |
|---|---|---|
| P1 - Data | Open Food Facts acquisition, curation, fixture validation | [Person 1](docs/roadmaps/PERSON_1_DATA.md) |
| P2 - Graph | Neo4j schema, idempotent import, indexes, graph queries | [Person 2](docs/roadmaps/PERSON_2_GRAPH.md) |
| P3 - Retrieval & Query | embeddings, vector + traversal retrieval, safe Text2Cypher | [Person 3](docs/roadmaps/PERSON_3_RAG_QUERY.md) |
| P4 - Audit & Demo | provenance, evaluation, final notebook, presentation | [Person 4](docs/roadmaps/PERSON_4_AUDIT_DEMO.md) |

## Quick start

Install Neo4j Desktop 2.2.1 with an Enterprise Developer instance running Neo4j **2026.06.x / Cypher 25**. All four laptops use that same baseline. Create/start the local instance, then create the dedicated database from the `system` database:

```cypher
CREATE DATABASE foodgraph IF NOT EXISTS;
```

Then, from the repository root:

```bash
conda env create -f environment.yml
conda activate environment
python -m pip install -e .
python -m ipykernel install --user --name environment --display-name "Python (environment)"
cp .env.example .env
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python scripts/import_graph.py
python scripts/import_embeddings.py
jupyter notebook notebooks/foodgraph_demo.ipynb
```

To rehearse a complete model outage without changing the notebook, execute it with
`FOODGRAPH_OFFLINE=1`; the exact-question vector and reviewed Cypher are loaded
from fixture-bound committed fallbacks. `FOODGRAPH_QUERY_MODEL` defaults to the
fast course model `gemma3:4b` for the live Text2Cypher step. Never commit `.env`.

## Project documentation

- [Loop Spec](docs/00_LOOP_SPEC.md)
- [Global roadmap](docs/01_GLOBAL_ROADMAP.md)
- [Architecture](docs/02_ARCHITECTURE.md)
- [Data contract](docs/03_DATA_CONTRACT.md)
- [Live demo script](docs/04_DEMO_SCRIPT.md)
- [Test plan](docs/05_TEST_PLAN.md)
- [Git workflow](docs/06_GIT_WORKFLOW.md)
- [Issue backlog](docs/07_ISSUE_BACKLOG.md)
- [Decision log](docs/08_DECISIONS.md)
- [Release handoff](docs/09_RELEASE_HANDOFF.md)
- [Live presentation deck](presentation/FoodGraph_Live_Demo.pptx)
- [Day-one checklist](docs/checklists/DAY_ONE.md)
- [Contributing](CONTRIBUTING.md)

## Canonical demo questions

1. **Grounded GraphRAG:** "Find breakfast products similar to a chocolate-hazelnut spread with no declared palm-oil marker in this snapshot; show allergens, brand, Nutri-Score, and evidence."
2. **Text2Cypher:** "Which brands have at least two products with Nutri-Score A or B and no declared palm-oil marker in this snapshot?"
3. **Audit:** "How do we know that this product declares this allergen in the snapshot, and when was that information captured?"

## License and attribution

The repository's original code and documentation will use the MIT License. Open Food Facts database content is available under the Open Database License; individual contents use the Database Contents License. Dataset attribution and snapshot metadata must remain attached to redistributed fixtures.
