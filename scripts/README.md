# Scripts

Command-line entry points:

- `fetch_off.py`: optional read-only Open Food Facts refresh to an explicit output directory;
- `validate_artifacts.py`: offline fixture/hash/model validation for embeddings, fallbacks, benchmark and agent replays;
- `validate_fixture.py`: deterministic contract and hash checks;
- `import_graph.py`: idempotent product and Recipe Studio import into database `foodgraph`;
- `import_embeddings.py`: validate and import committed vectors without an endpoint;
- `reset_graph.py`: explicit, local-only reset guarded by a typed confirmation;
- `smoke_test.py`: minimal product/vector/recipe end-to-end local verification.
- `run_competition_evaluation.py`: execute the fixture-bound 32-case live-model benchmark, write the report even on case failures, and return non-zero unless all cases pass;
- `suggest_recipe_aliases.py`: offline-only Nomic nearest-neighbor aid for human review of unmatched recipe ingredient aliases; its output is never consumed at runtime;
- `preflight.py`: fail-fast fixture, artifact, unit, frontend and Neo4j gates, with optional offline-notebook and `--include-live-evaluation` checks. The live benchmark is not a deterministic default gate.
- `run_web_demo.py`: start the localhost API and React Evidence Workbench together, with `--offline` and explicit `--env-file` support.
- `refresh_wikibooks_recipes.py`: optional official-API refresh of the
  revision-pinned Wikibooks Cookbook snapshot and manifest; `--reparse-existing`
  applies parser fixes to the pinned snapshot offline without changing revisions.
- `refresh_recipe_images.py`: optional, rate-limited maintainer refresh that
  caches source-declared Wikibooks/Wikimedia thumbnails and their attribution
  manifest for fully offline Recipe Studio cards.
- `import_recipe_network.py`: validate and idempotently import the committed
  recipe snapshot, explicit OFF taxonomy extensions, version-scoped ingredients
  and deterministic semantic links into local `foodgraph`.
- `refresh_ingredient_taxonomy_extensions.py`: maintainer-only build of the
  recipe-scoped extension artifact from a local copy of OFF's ingredient
  taxonomy pinned to a full source commit; runtime never fetches it.
- `backfill_activity_snapshots.py`: preview or apply the one-time, idempotent
  reconstruction of supported legacy history entries, explicitly preserving
  their `legacy_reconstruction` provenance.

Each script must support `--help`, fail with a non-zero exit code, and avoid printing secrets.
