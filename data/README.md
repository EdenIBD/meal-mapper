# Data layout

- `fixtures/products.json`: committed, curated Open Food Facts snapshot used by every laptop and the live demo.
- `fixtures/manifest.json`: capture metadata, source URLs, record count, schema version, and SHA-256.
- `fixtures/product_embeddings.json`: committed fixture-bound vectors for offline setup.
- `fixtures/fallbacks.json`: canonical query-vector and reviewed Text2Cypher fallbacks only.
- `recipes/recipes.json`: original canonical Recipe Studio templates with explicit fixture product candidates.
- `recipes/manifest.json`: recipe hash/count metadata bound to the exact product fixture SHA-256.
- `recipe_network/wikibooks-recipes.json` is the committed 320-recipe
  Wikibooks Cookbook snapshot; its manifest pins byte count, SHA-256, recipe
  count and extractor version. Every recipe retains an immutable revision URL.
- External refresh is an explicit maintainer action. The source contract is in
  `docs/16_RECIPE_NETWORK_IDENTITY_LOOP_SPEC.md`; the demo never scrapes a
  website.
- `raw/`: optional local API responses; ignored unless a reviewed snapshot is promoted.

The authoritative field and normalization contract is `docs/03_DATA_CONTRACT.md`. Never make the live demo depend on a fresh API call.
