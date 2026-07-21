# Scripts

Planned command-line entry points:

- `fetch_products.py`: optional read-only Open Food Facts refresh;
- `validate_fixture.py`: deterministic contract and hash checks;
- `import_graph.py`: idempotent import into database `foodgraph`;
- `import_embeddings.py`: validate and import committed vectors without an endpoint;
- `reset_graph.py`: explicit, local-only reset guarded by a typed confirmation;
- `smoke_test.py`: minimal end-to-end local verification.

Each script must support `--help`, fail with a non-zero exit code, and avoid printing secrets.
