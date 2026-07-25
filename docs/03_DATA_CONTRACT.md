# Data contract

The committed Open Food Facts product dataset contract consists of exactly two files:

- `data/fixtures/products.json` — UTF-8 JSON array of normalized Open Food Facts product records;
- `data/fixtures/manifest.json` — source, capture, selection, validation, count, and SHA-256 metadata.

`data/raw/` may contain ignored local API responses. It is never required to run the demo and must not be committed accidentally.

Two derived, fixture-bound retrieval artifacts may also be committed:

- `data/fixtures/product_embeddings.json` contains one 768-dimensional vector for every product, plus fixture SHA-256, model, dimension, and generation time;
- `data/fixtures/fallbacks.json` contains only the canonical query vector and last reviewed Text2Cypher fallback.

Both are owned by the retrieval workstream, are validated against the fixture hash, and contain no credentials. They are not Open Food Facts source records.

A separate original recipe bundle is committed under `data/recipes/`:

- `recipes.json` contains canonical recipe templates, ingredient slots,
  explicit product candidates, quantities, ordered steps and tools;
- `manifest.json` records its schema version, counts, canonical byte length,
  SHA-256 and the exact product fixture SHA-256 it references.

Recipe validation fails on an unknown product code, duplicate identity,
non-positive quantity, broken step order, incorrect count/hash or non-canonical
JSON. It never fetches live data and never changes the product fixture.

The external recipe network under `data/recipe_network/` is a separate source
contract. It contains 320 Wikibooks Cookbook rows with stable `page_id`, pinned
`revision_id`, immutable `revision_url`, source categories, raw ingredient
evidence and normalized ingredient names. Its manifest binds exact bytes and
count. Diet tags may come only from explicit source categories and retain
`basis: source-category`; absence is not a suitability conclusion.

An `IngredientConcept` links to an existing FoodGraph `Ingredient` by normalized
exact identity, a reviewed semantic alias, or a conservative contained-term
lexical candidate. The relationship records channel, method, score, matcher
version and review status. Contained-term links are explicitly `reviewed=false`
and score below exact/alias links; unmatched concepts remain valid and visible.

The separate `data/ingredient_taxonomy/` bundle is an explicit vocabulary
extension, not product evidence. It contains a recipe-relevant, ancestor-closed
subset parsed from the official Open Food Facts
`taxonomies/food/ingredients.txt` source at one full Git commit. Its manifest
binds exact artifact/source bytes, source commit, recipe snapshot SHA-256 and
product fixture SHA-256. Runtime loading fails on any hash or binding mismatch.

Only entries selected as `recipe-unmatched-target` may resolve a recipe concept;
included ancestors exist solely for `IS_A` traversal. A unique English
name/synonym or reviewed alias creates
`IngredientConcept-[:MATCHES_OFF_TAXON]->IngredientTaxon`. Every taxon and
relationship is marked `extension=true` and `product_observed=false`.
Extensions never create `Product→IngredientTaxon`, `CONTAINS`, `Fact` or
`Source` product claims and never contribute candidate products. Coverage must
therefore report product-backed links, taxonomy-extension resolutions and
unresolved vocabulary separately.

`data/usda_pantry/` is a third, separate source contract for generic recipe
ingredients that are absent from the reviewed product snapshot. Its canonical
`ingredients.json` has one row for every normalized Wikibooks ingredient and
its `manifest.json` pins exact bytes, capture time and the USDA FoodData
Central selection. A resolved row contains the original recipe ingredient,
FDC ID, data type, source URL and per-100g kcal/macronutrients; an unresolved
row is retained explicitly rather than silently substituted. The capture reads
`USDA_FDC_API_KEY` only from a local ignored environment file; the key never
enters either artifact. USDA pantry rows are generic source ingredients, not
branded products, so they create no product, Nutri-Score, allergen or medical
suitability claim.

## Recipe semantics

- Ingredient amounts are grams and scale linearly from `base_servings`.
- Candidate order is deterministic; an explicit user selection takes priority.
- An exclusion checks only `allergens_tags[]` declarations in the captured
  fixture. Missing declarations are not evidence of absence or safety.
- Each nutrient is calculated independently. If any selected product lacks that
  nutrient, the corresponding total and per-serving value are `null`, with
  explicit coverage metadata.
- Product images and product facts retain their Open Food Facts source URLs and
  capture time. Recipe authorship and instructions use the original project
  recipe source, not Open Food Facts.
- Candidate mappings are reviewed options, not equivalence claims.
- External Wikibooks instructions are preserved as source references. Their
  quantities are not normalized by the source corpus, so Meal Mapper may show
  per-100g USDA nutrition and coverage, but must not fabricate a recipe total
  or per-serving nutrition where quantities are unavailable.

## Source and capture

The acquisition script performs read-only `GET` requests against the current Open Food Facts product endpoint documented at [Get Product Data](https://openfoodfacts.github.io/documentation/docs/Product-Opener/v3/products/get-api-v3-product-code/). It sends an identifying `User-Agent`, requests only the fields below, follows documented rate limits, and records the API version and request recipe in the manifest. Live refresh is optional; the committed fixture is authoritative for the release.

The release fixture contains 100-200 curated products. Inclusion requires:

- a unique numeric barcode, non-empty product name, source timestamp, at least one brand, category, and ingredient tag;
- sufficient coverage for all three canonical questions, including at least one declared palm-oil ingredient, several no-declared-palm-oil candidates, at least two qualifying brands for the Text2Cypher result, and at least one allergen fact used in the audit;
- structured taxonomy arrays from Open Food Facts rather than free-text inference.

Selection demonstrates the queries; it is not statistically representative of Open Food Facts or of foods generally.

## `products.json` shape

The root value is an array, sorted ascending by `code`. Every product object has exactly these keys; nullable values are represented by JSON `null`, never empty strings or sentinel strings such as `"unknown"`.

```json
{
  "additives_tags": ["en:e322"],
  "allergens_tags": ["en:milk", "en:nuts"],
  "brands_tags": ["example-brand"],
  "categories_tags": ["en:chocolate-spreads"],
  "code": "1234567890123",
  "image_front_url": "https://images.openfoodfacts.org/...",
  "ingredients_tags": ["en:sugar", "en:hazelnut"],
  "labels_tags": ["en:vegetarian"],
  "lang": "en",
  "last_modified_t": 1700000000,
  "nova_group": 4,
  "nutriments": {
    "carbohydrates_100g": 57.5,
    "energy_kcal_100g": 539.0,
    "fat_100g": 30.9,
    "fiber_100g": null,
    "proteins_100g": 6.3,
    "salt_100g": 0.11,
    "saturated_fat_100g": 10.6,
    "sugars_100g": 56.3
  },
  "nutriscore_grade": "e",
  "product_name": "Example spread",
  "source_url": "https://world.openfoodfacts.org/product/1234567890123"
}
```

### Field rules

| Field | Type | Required value | Rule / use |
|---|---|---:|---|
| `code` | string | Yes | 8-14 ASCII digits; preserved as a string; unique identity |
| `product_name` | string | Yes | Unicode, trimmed, non-empty; display and embedding text |
| `lang` | string | Yes | Lowercase two-letter source language |
| `brands_tags` | string array | Yes, >=1 | Brand identities and `MADE_BY` |
| `categories_tags` | string array | Yes, >=1 | Taxonomy identities and `IN_CATEGORY` |
| `ingredients_tags` | string array | Yes, >=1 | Taxonomy identities and `CONTAINS` |
| `allergens_tags` | string array | Array required; may be empty | Declared allergen evidence only |
| `additives_tags` | string array | Array required; may be empty | `CONTAINS_ADDITIVE` |
| `labels_tags` | string array | Array required; may be empty | `HAS_LABEL` |
| `nutriscore_grade` | string or null | Optional | Lowercase `a`-`e`; null means not available |
| `nova_group` | integer or null | Optional | Integer 1-4; retained for explanation, not a canonical filter |
| `nutriments` | object | Yes | Contains every key listed below; values are finite numbers >=0 or null |
| `image_front_url` | HTTPS URL or null | Optional | Reference only; images are not bundled |
| `source_url` | HTTPS URL | Yes | Canonical product page rebuilt from normalized `code` |
| `last_modified_t` | integer | Yes | Positive upstream Unix timestamp in seconds |

Required nutriment keys are `energy_kcal_100g`, `fat_100g`, `saturated_fat_100g`, `carbohydrates_100g`, `sugars_100g`, `fiber_100g`, `proteins_100g`, and `salt_100g`. A key is always present even when its value is null. The fixture must include non-null Nutri-Score and nutrient values for the specific products shown during the demo.

## Deterministic normalization

Apply these operations in order:

1. Read the API product object; reject missing or invalid required values.
2. Preserve `code` as digits so leading zeroes are never lost. Trim Unicode strings; convert empty optional strings to null.
3. Request taxonomy tags with English tag labels (`tags_lc=en`). For each `*_tags` array, trim, lowercase, remove empty entries, deduplicate, and sort by Unicode code point. Do not infer tags from free text.
4. Map upstream nutriment names to the underscore keys above: notably `energy-kcal_100g -> energy_kcal_100g` and `saturated-fat_100g -> saturated_fat_100g`. Accept only finite JSON numbers >=0; preserve their precision and do not calculate missing values.
5. Normalize `nutriscore_grade` to lowercase `a`-`e`; all other values become null. Accept `nova_group` only as integer 1-4.
6. Rebuild `source_url` as `https://world.openfoodfacts.org/product/<code>`. Preserve a valid HTTPS `image_front_url`; otherwise use null.
7. Sort objects by `code`. Serialize UTF-8 JSON with keys sorted, two-space indentation, LF line endings, no ASCII escaping, and one final newline.

Normalization never treats an empty allergen/ingredient array as proof that an allergen/ingredient is absent. “No declared palm oil” means only that normalized `ingredients_tags` lacks `en:palm-oil` in this captured record.

## `manifest.json` contract

The manifest has this exact top-level shape; a promoted fixture contains real values, not placeholders:

```json
{
  "captured_at": "2026-07-21T12:00:00Z",
  "fixture": {
    "bytes": 123456,
    "path": "data/fixtures/products.json",
    "record_count": 120,
    "sha256": "64-lowercase-hex-characters"
  },
  "generator": {
    "command": "python scripts/fetch_off.py --target 130 --output-dir data/fixtures",
    "contract_version": "1.0"
  },
  "license": {
    "attribution": "Contains information from Open Food Facts, made available under the Open Database License.",
    "database": "ODbL-1.0",
    "images": "CC-BY-SA",
    "individual_contents": "DbCL-1.0"
  },
  "selection": {
    "accepted_count": 120,
    "input_count": 128,
    "rejected_count": 8
  },
  "source": {
    "api_version": "v3",
    "fields": ["code", "product_name"],
    "name": "Open Food Facts",
    "request_url_template": "https://world.openfoodfacts.org/api/v3/product/{code}",
    "user_agent": "foodgraph-kg-assistant/<version> (<repository-or-contact>)"
  },
  "snapshot_id": "off-20260721-<first-12-fixture-sha256>",
  "validation_counts": {
    "additives": 24,
    "agents": 1,
    "allergens": 14,
    "brands": 46,
    "categories": 38,
    "fact_candidates": 3400,
    "ingredients": 620,
    "labels": 55,
    "products": 120,
    "sources": 120
  }
}
```

`source.fields` contains the complete sorted upstream field list used for the capture, not the abbreviated example. `captured_at` is one UTC timestamp for the capture run. `snapshot_id` uses that date and the first 12 characters of the final fixture hash. `input_count = accepted_count + rejected_count`; `fixture.record_count = accepted_count = validation_counts.products`. `validation_counts` are calculated from normalized unique values, and `fact_candidates` follows the mapping in `docs/02_ARCHITECTURE.md`.

The SHA-256 is calculated over the exact committed bytes of `products.json`; the manifest does not hash itself. `bytes` is the exact byte size. Because the request URL template, field list, ordered fixture codes, capture time, and generator version are recorded, every product request can be reconstructed. Failed/rejected product payloads stay local under ignored `data/raw/` and are counted but not redistributed.

## Validation gates

`python scripts/validate_fixture.py` must fail non-zero on any of these conditions:

- missing file/key, wrong type, unknown product key or nutriment key;
- noncanonical ordering/serialization, duplicate product code, duplicate tag, invalid enum/number/URL/timestamp;
- product count outside 100-200 or a selection requirement not met;
- manifest arithmetic/count mismatch, byte-size mismatch, or SHA-256 mismatch;
- a fixture or manifest containing credential-like keys or values.

On success it prints one concise report containing fixture SHA-256, bytes, product count, unique entity counts, fact-candidate count, and nullable-field coverage. Hash, bytes, product/entity counts, and fact-candidate count must equal the manifest; coverage is a calculated diagnostic. Import compares its created entity/source/fact counts with the same manifest and the graph smoke test verifies one known audit fact.

`product_embeddings.json` is sorted by product code and contains exactly the same product-code set as `products.json`. Every vector has exactly 768 finite numbers. Its `fixture_sha256` equals the manifest hash and its `model` equals the configured demo embedding model. `scripts/import_embeddings.py` validates all of these conditions before writing any `Product.embedding`; no endpoint is needed on a fresh or offline laptop.

## Provenance semantics

Each normalized product record creates one `Source` carrying `source_url`, manifest `captured_at`, `last_modified_t`, snapshot ID, and fixture SHA-256. Each projected value creates a `Fact` whose `source_field` is the exact fixture path, for example `allergens_tags[]` or `nutriments.sugars_100g`. Every fact is attributed to source agent `openfoodfacts-community`. Contributor identifiers are excluded from the committed MVP fixture because field-level authorship is not captured and is not required to prove source and time.

The default fact confidence is `1.0` with kind `structured-copy`: it measures deterministic extraction from the structured snapshot, not correctness, completeness, safety, or scientific certainty.

## License, attribution, and publication

Open Food Facts states that its database is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/), individual contents under the Database Contents License, and product images under CC BY-SA; it also warns that voluntarily contributed data may be incomplete or inaccurate. See the [official API introduction](https://openfoodfacts.github.io/openfoodfacts-server/api/).

- Keep `NOTICE.md`, this contract, and the manifest with every redistributed fixture or graph export.
- Attribute the source in README/notebook output: “Contains information from Open Food Facts, made available under the Open Database License.”
- Treat the fixture and a publicly redistributed derived database under the applicable Open Food Facts data terms; the repository MIT license applies only to original code/documentation.
- Store image URLs only. If the demo displays an upstream image, preserve Open Food Facts attribution and comply with the stated CC BY-SA terms; do not commit image binaries for this release.
- Never imply endorsement by Open Food Facts, and always show the crowdsourced-data disclaimer.

This is an engineering contract, not legal advice; if redistribution changes materially, re-check the current Open Food Facts reuse terms before release.
