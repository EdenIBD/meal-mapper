# Release handoff

## Candidate state

The functional candidate is verified on the primary laptop against the committed snapshot and local Neo4j database `foodgraph`. It is not yet tagged: G9 requires a clean-clone rehearsal on a different team laptop, and FG-014 requires all four owners to approve the same candidate commit.

Use `presentation/FoodGraph_Live_Demo.pptx` for the short framing before the notebook. It is a seven-slide, editable PowerPoint deck covering the problem, frozen evidence base, architecture, three demo guarantees, Text2Cypher guard, audit trail, and close. It supports the live demo; it does not replace it.

| Evidence | Verified value |
|---|---|
| Snapshot | `off-20260721-e383affaf5f5` |
| Fixture SHA-256 | `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a` |
| Products / facts | 130 / 7,490 |
| Product vectors | 130 x 768, `nomic-embed-text` |
| Unit suite | 52 passing, including the final Text2Cypher guard regressions |
| Graph import | two consecutive runs produced identical counts |
| Vector index | `foodgraph_product_embedding`, `ONLINE`, dimension 768 |
| Notebook | live-model and `FOODGRAPH_OFFLINE=1` executions completed top-to-bottom |
| Secret boundary | only `.env.example` is tracked; credentials remain local |

The live Text2Cypher model may produce an unsafe or incomplete query. In the verified run it omitted the required literal `LIMIT`; FoodGraph displayed and rejected that query, then labeled and executed the fixture-bound reviewed fallback. This is expected behavior and a useful part of the demonstration.

## Per-laptop setup

Each contributor uses the repository's `environment` Conda environment and local Neo4j database `foodgraph`. Never reuse the old `kg-session` environment.

```bash
git clone https://github.com/teopaleface/foodgraph-kg-assistant.git
cd foodgraph-kg-assistant
conda env create -f environment.yml
conda activate environment
python -m pip install -e .
python -m ipykernel install --user --name environment --display-name "Python (environment)"
cp .env.example .env
```

Fill only the local `.env`, create/start `foodgraph` in Neo4j, then run:

```bash
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python -m unittest discover -s tests -v
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python scripts/smoke_test.py
FOODGRAPH_OFFLINE=1 jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-offline.ipynb \
  --ExecutePreprocessor.timeout=300
```

The second import must report the same graph counts. The temporary executed notebook stays outside the repository.

## Team sign-off

1. Add the four GitHub usernames as collaborators and assign P1-P4 issues according to `docs/roadmaps/`.
2. On a laptop that did not build the feature, clone `main` into a new directory and complete every command above without local patches.
3. Record laptop owner, exact commit SHA, fixture SHA, command results, demo duration, and fallback result in FG-013.
4. Have each owner sign their gate in FG-014.
5. Only after G0-G9 pass on the same commit, create and push `demo-v1`.

Do not tag a commit that requires an uncommitted file, a network request, or a presenter-specific notebook output.
