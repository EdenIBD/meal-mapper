# Data layout

- `fixtures/products.json`: committed, curated Open Food Facts snapshot used by every laptop and the live demo.
- `fixtures/manifest.json`: capture metadata, source URLs, record count, schema version, and SHA-256.
- `fixtures/product_embeddings.json`: committed fixture-bound vectors for offline setup.
- `fixtures/fallbacks.json`: canonical query-vector and reviewed Text2Cypher fallbacks only.
- `raw/`: optional local API responses; ignored unless a reviewed snapshot is promoted.

The authoritative field and normalization contract is `docs/03_DATA_CONTRACT.md`. Never make the live demo depend on a fresh API call.
