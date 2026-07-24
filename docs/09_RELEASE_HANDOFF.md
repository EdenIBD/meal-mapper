# Release handoff

## Candidate state

The functional candidate is verified on the primary laptop against the committed snapshot and local Neo4j database `foodgraph`. It is not yet tagged: G9 requires a clean-clone rehearsal on a different team laptop, and FG-014 requires all four owners to approve the same candidate commit.

Use `presentation/FoodGraph_Competition_Demo.pptx` for the 10-12 minute
competition narrative. It covers the KG core, controlled agent, visible repair,
deterministic Evidence Record, measured results and limitations. Switch to the Evidence
Workbench for the live execution and keep the notebook as the executable
reference/fallback; the deck supports rather than replaces them.

| Evidence | Verified value |
|---|---|
| Snapshot | `off-20260721-e383affaf5f5` |
| Fixture SHA-256 | `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a` |
| Products / facts | 130 / 7,490 |
| Product vectors | 130 x 768, `nomic-embed-text` |
| Unit suite | Run the current full suite at handoff; it covers recipe composition, schema-guided planning, free-input API, hybrid/offline lexical retrieval, bounded conversations, the public evaluation-report contract, agent tool-order, evidence and notebook contracts. |
| Graph import | two consecutive runs produced identical counts |
| Vector index | `product_embedding`, `ONLINE`, dimension 768 |
| Notebook | forced-offline execution completed top-to-bottom; live model behavior is measured separately by the benchmark and Workbench |
| Competition evaluation | 30/32 live-model cases; unsafe 10/10, audit 5/5, replay agent 2/2, retrieval 3/5, schema-guided structured 10/10; 0.920→1.000 category precision; 1.000 source coverage |
| Workbench | production build passes; nine-page sidebar workspace verified; Ground, direct/read-only Query, Audit and Agent flows return real local output; Recipe Studio composes both templates with quantities, calculated nutrition, product images, graph and sources; Evaluation reads the fixture-matched 30/32 versioned report and retains both misses; process-local Conversations supports certified source/allergen/comparison follow-ups and New conversation; 1280 desktop, 768 tablet and 375 mobile pass without console errors or horizontal document overflow |
| Secret boundary | only `.env.example` is tracked; credentials remain local |

The live Text2Cypher path first asks the 4B model for a constrained semantic plan, validates its slots, compiles an allowlisted Cypher shape, then applies the same read-only validator and Neo4j `EXPLAIN`. Unsupported plans may use the strict direct generator; only the exact canonical question can use the labeled reviewed fallback.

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
python -m pytest -q
python scripts/import_graph.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python scripts/smoke_test.py
cd frontend && npm install && npm run typecheck && npm run build && cd ..
FOODGRAPH_OFFLINE=1 jupyter nbconvert --execute notebooks/foodgraph_demo.ipynb \
  --to notebook --output /tmp/foodgraph-demo-offline.ipynb \
  --ExecutePreprocessor.timeout=300
```

Regenerate the diagnostic live-model report separately with
`python scripts/run_competition_evaluation.py`. It writes the artifacts and
currently exits non-zero for the measured 30/32 score; do not treat that as a
fixture, graph or safety-gate failure.

Then start the Workbench in the terminal that remains open during the demo:

```bash
python scripts/run_web_demo.py
```

The second import must report the same graph counts. The temporary executed notebook stays outside the repository.

After the database exists, the equivalent non-destructive release check is:

```bash
python scripts/preflight.py --include-notebook
```

## Team sign-off

1. Add the four GitHub usernames as collaborators and assign P1-P4 issues according to `docs/roadmaps/`.
2. On a laptop that did not build the feature, clone `main` into a new directory and complete every command above without local patches.
3. Record laptop owner, exact commit SHA, fixture SHA, command results, demo duration, and fallback result in FG-013.
4. Have each owner sign their gate in FG-014.
5. Only after G0-G9 pass on the same commit, create and push `demo-v1`.

Do not tag a commit that requires an uncommitted file, a network request, or a presenter-specific notebook output.
