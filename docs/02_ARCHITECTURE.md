# Architecture

FoodGraph is one local pipeline with two presentation surfaces: the primary React Evidence Workbench and the executable Jupyter reference notebook. The committed fixture is the data authority for the demo; Neo4j is a reproducible projection of it, never the only copy.

The runtime baseline is Neo4j Desktop 2.2.1 with an Enterprise Developer instance on Neo4j 2026.06.x and Cypher 25. This is required by the `SEARCH ... VECTOR INDEX` clause and by the dedicated `foodgraph` database. Setup fails loudly on a different server version, edition, or database name.

## Runtime flow

```mermaid
flowchart LR
    F["Committed products + manifest"] --> V["Validate contract and SHA-256"]
    V --> I["Idempotent importer"]
    I --> N["Local Neo4j: foodgraph"]
    Q["Workbench or notebook question"] --> E["Embedding or Text2Cypher"]
    E --> N
    N --> C["Retrieved subgraph + provenance"]
    C --> O["Grounded answer"]
```

There are two explicit query paths:

1. **GraphRAG:** embed and tokenize the same question, fuse candidates from
   `product_embedding` and `product_lexical`, traverse the allowlisted graph,
   and answer only from returned context.
2. **Text2Cypher:** generate a structured query, print it, validate it as read-only, run `EXPLAIN`, then execute it in a read transaction.

The audit path is ordinary Cypher over `Product -> Fact -> Source/Agent`; it requires no separate service.

Recipe Studio is a third, deterministic application path. It validates a
separate recipe bundle against the frozen product fixture, selects only
explicitly mapped products, calculates label-based nutrition and returns a
fixed recipe composition graph. It does not extend Text2Cypher and does not
allow an LLM to invent quantities, steps or nutrition.

## Competition control layer

The Evidence Agent composes the same three paths through an allowlisted local
registry. The model can request only semantic search, structured graph query or
claim audit. A fixed `RunContract`, maximum model-turn/tool-call budgets and a deterministic
evidence gate remain outside the model. The visible agent answer is rendered
from associated audited tool payloads—not from free-form model prose—and is returned with an Evidence Record only after the contract passes. Committed replay
messages make the control behavior reproducible without a network or model.

The Conversations surface adds a bounded process-local session around this
same control layer. It stores at most eight secret-safe turns per session and
64 sessions per API process. Explicit provenance, previous-result allergen and
first-two comparison follow-ups are resolved from the prior certificate and
frozen fixture; other live follow-ups receive compact certified history and
must pass a fresh Search → Audit gate. The session store is neither a new
source of truth nor persistent memory.

## Minimal graph model

```mermaid
flowchart LR
    P["Product"] -->|"MADE_BY"| B["Brand"]
    P -->|"IN_CATEGORY"| C["Category"]
    P -->|"CONTAINS"| I["Ingredient"]
    P -->|"DECLARES_ALLERGEN"| A["Allergen"]
    P -->|"CONTAINS_ADDITIVE"| D["Additive"]
    P -->|"HAS_LABEL"| L["Label"]
    P -->|"HAS_FACT"| F["Fact"]
    F -->|"VALUE_NODE when categorical"| V["Brand / Category / Ingredient / Allergen / Additive / Label"]
    F -->|"OBSERVED_IN"| S["Source"]
    F -->|"ATTRIBUTED_TO"| G["Agent"]
```

Direct relationships keep demo queries readable. `Fact` nodes duplicate only evidence-bearing claims so a result can answer “how do we know?”. This deliberate duplication is the only denormalization.

The Wikibooks bridge has two deliberately different destinations:

```mermaid
flowchart LR
    C["IngredientConcept"] -->|"MATCHES_FOODGRAPH_INGREDIENT<br/>product-backed"| I["Ingredient"]
    C -->|"MATCHES_OFF_TAXON<br/>explicit extension"| T["IngredientTaxon"]
    T -->|"IS_A"| P["IngredientTaxon parent"]
    T -->|"DEFINED_IN"| S["IngredientTaxonomySnapshot"]
    Product["Product"] -->|"CONTAINS"| I
```

`IngredientTaxon` is never merged with product `Ingredient`. Extension nodes
carry `extension=true` and `product_observed=false`; they resolve vocabulary
but cannot generate product candidates or product-presence claims.

### Labels and properties

| Label | Identity | Properties |
|---|---|---|
| `Product` | `code` | `name`, `lang`, `nutriscore_grade`, normalized `*_100g` values, `embedding_text`, `embedding`, `embedding_model`, `snapshot_id` |
| `Brand` | `tag` | none for MVP; display the source tag |
| `Category` | `tag` | none for MVP; display the source tag |
| `Ingredient` | `tag` | none for MVP; display the source tag |
| `Allergen` | `tag` | none for MVP; display the source tag |
| `Additive` | `tag` | none for MVP; display the source tag |
| `Label` | `tag` | none for MVP; display the source tag |
| `Fact` | `id` | `predicate`, `source_field`, `value_text` or `value_number`, `confidence`, `confidence_kind` |
| `Source` | `id` | `url`, `captured_at`, `off_last_modified_t`, `snapshot_id`, `snapshot_sha256` |
| `Agent` | `id` | `display_name`, `kind` |
| `Recipe` | `id` | `name`, `description`, `base_servings`, `total_time_minutes` |
| `IngredientSlot` | `id` | `name`, `position`, `required_grams` |
| `RecipeStep` | `id` | `position`, `instruction`, `duration_minutes` |
| `Tool` | `id` | `name` |
| `IngredientTaxon` | `tag` | `name_en`, `synonyms_en`, `selection_reason`, `source_line`, `extension`, `product_observed` |
| `IngredientTaxonomySnapshot` | `id` | source commit/hash/URL, capture/license/attribution, bound recipe/product hashes, snapshot hash |

`Fact.id` is SHA-256 of canonical JSON `[snapshot_id, product_code, predicate, value]`. `Source.id` is `off:<code>@<last_modified_t>`. A categorical fact points to its entity with `VALUE_NODE`; a scalar fact uses exactly one of `value_text` or `value_number`. `confidence=1.0` and `confidence_kind="structured-copy"` mean the value was copied from a structured fixture field; this is extraction confidence, not a claim that crowdsourced data is objectively correct.

Every fact is attributed to agent `openfoodfacts-community` with kind `source-community`. Contributor identifiers are not retained in the MVP because field-level authorship would require a separately captured Open Food Facts blame record and is outside scope.

### Fixture-to-graph mapping

| Fixture field | Direct projection | Fact predicate |
|---|---|---|
| `brands_tags[]` | `MADE_BY -> Brand` | `brand` |
| `categories_tags[]` | `IN_CATEGORY -> Category` | `category` |
| `ingredients_tags[]` | `CONTAINS -> Ingredient` | `contains_ingredient` |
| `allergens_tags[]` | `DECLARES_ALLERGEN -> Allergen` | `declares_allergen` |
| `additives_tags[]` | `CONTAINS_ADDITIVE -> Additive` | `contains_additive` |
| `labels_tags[]` | `HAS_LABEL -> Label` | `has_label` |
| `product_name` | `Product.name` | `product_name` |
| `nutriscore_grade` | `Product.nutriscore_grade` | `nutriscore_grade` |
| non-null `nutriments.*` | `Product.<name>` | `nutriment.<name>` |

Every fact connects to the product's `Source` and `Agent`. Empty optional fields create neither direct relationships nor facts.

## Constraints and index

Create one uniqueness constraint for each identity above. The required names are `product_code`, `brand_tag`, `category_tag`, `ingredient_tag`, `allergen_tag`, `additive_tag`, `label_tag`, `fact_id`, `source_id`, and `agent_id`.

The vector index contract is:

```cypher
CREATE VECTOR INDEX product_embedding IF NOT EXISTS
FOR (p:Product) ON (p.embedding)
OPTIONS {indexConfig: {
  `vector.dimensions`: 768,
  `vector.similarity_function`: 'cosine'
}}
```

`embedding_text` is deterministic: product name followed by sorted brand, category, ingredient, additive, and label tags plus a non-null Nutri-Score. The embedding model must return exactly 768 finite numbers; otherwise import fails. Store its configured model name in `embedding_model`. Wait until `SHOW VECTOR INDEXES` reports `product_embedding` as `ONLINE` before vector queries.

All import writes use `MERGE` on the documented identities, set properties from the fixture, and merge relationships. Running the complete import twice must leave node and relationship counts unchanged.

The importer records the active fixture SHA-256 in graph metadata. If the database already contains another fixture hash, it refuses to mix snapshots and prints the explicit local-only reset command. P2 owns `scripts/reset_graph.py`; it requires database `foodgraph` plus the typed confirmation `--confirm-delete-demo-data`. It deletes only this project database's demo graph and is never run automatically.

## Module boundaries

| File | Responsibility | Must not do |
|---|---|---|
| `src/foodgraph/data.py` | Load, normalize, and validate fixture/manifest | Connect to Neo4j or an LLM |
| `src/foodgraph/graph.py` and `cypher/` | Connection boundary, constraints, index, idempotent projection, canonical Cypher | Fetch network data or format answers |
| `src/foodgraph/retrieval.py` | Generate/validate fixture-bound embeddings, upsert the contracted `Product.embedding`, hybrid lexical/vector search, graph expansion, compact grounded context | Mutate any other graph property or structure |
| `src/foodgraph/query.py` | Generate/validate Cypher, run `EXPLAIN`, then execute read-only | Generate answers or silently rewrite unsafe queries |
| `src/foodgraph/audit.py` | Provenance query, checks, and result shaping | Duplicate import logic |
| `src/foodgraph/agent_tools.py` | Three public schemas, per-run state and trusted handlers | Expose a driver or arbitrary execution to the model |
| `src/foodgraph/agent.py` | Bounded tool loop, replay/live endpoint adapters and secret-safe trace | Decide database safety or weaken the run contract |
| `src/foodgraph/evidence.py` | Deterministic answer renderer, association gate and Evidence Record | Execute tools or accept free-form model prose as factual output |
| `src/foodgraph/conversation.py` | Bounded process-local sessions and narrow certified follow-up resolution | Persist chat data, weaken evidence gates or impersonate arbitrary replay answers |
| `src/foodgraph/identity.py` | Owner-scoped local accounts, saved conversations, recipe drafts and complete searchable/paginated interaction history with conversation-linked cleanup | Expose password verifiers/session tokens, mix users or automatically prune retained history |
| `src/foodgraph/evaluation.py` | Fixture-bound 32-case evaluation and report rendering | Mutate the graph or claim population-level validity |
| `src/foodgraph/recipes.py` | Validate recipe data, select mapped products, scale quantities, calculate nutrition and shape the recipe graph | Invent recipe content, replace missing values or claim safety/equivalence |
| `data/fixtures/product_embeddings.json` | Fixture-bound 768-dimensional embedding for every committed product | Store credentials or embeddings for another fixture/model |
| `data/fixtures/fallbacks.json` | Fixture-bound canonical query vector and validated Cypher fallback | Store credentials, general caches, product embeddings, or source facts |
| `scripts/import_embeddings.py` | Validate and import committed product embeddings for offline setup | Call the embedding endpoint or change graph structure |
| `scripts/*.py` | Thin CLI wrappers around these modules | Contain business rules available only to the CLI |
| `notebooks/foodgraph_demo.ipynb` | Compose and present the three flows | Become the only implementation of a rule |
| `src/foodgraph/api.py` | Localhost-only typed HTTP boundary over the existing services | Duplicate graph, safety, agent or evidence rules |
| `frontend/` | Present the nine-page Workbench, Recipe Studio and bounded conversation thread | Hold credentials, execute Cypher or invent evidence |
| `data/recipes/` | Original recipe templates and a manifest bound to the product fixture hash | Store generated advice, secrets or unreviewed product IDs |
| `data/recipe_network/` | Revision-pinned Wikibooks recipes and hash manifest for offline search/import | Claim external nutrition, hide attribution or require stage-time network |
| `data/ingredient_taxonomy/` | Pinned, recipe-scoped OFF ingredient taxonomy extension with source and fixture bindings | Pretend extension taxons were observed in products |
| `data/usda_pantry/` | Hash-bound USDA FoodData Central generic ingredient snapshot used only to cover Wikibooks recipe vocabulary | Create branded product claims, infer allergens/Nutri-Score, or fabricate recipe quantities |
| `src/foodgraph/ingredient_taxonomy.py` | Parse, validate, match and project explicit taxonomy extensions | Create product evidence or match ancestor-only entries |
| `src/foodgraph/recipe_network.py` | Validate the snapshot, project stable versions/concepts, record exact/reviewed-semantic/conservative-lexical bridge methods and serve scored bounded search | Hide unreviewed bridge methods or promote external recipes to certified templates |
| `scripts/run_web_demo.py` | Start and stop the API and Vite processes together | Print secrets or mutate the graph |

Configuration comes only from `.env` using the keys in `.env.example`. The database name is always passed explicitly and must equal `foodgraph` for demo commands.

### Recipe graph boundary

Recipe nodes use project marker `foodgraph-recipe-studio`; captured Open Food
Facts nodes keep `foodgraph-project`. Recipe import adds `Recipe`,
`IngredientSlot`, `RecipeStep`, `Tool` and recipe provenance facts while
reusing existing `Product` nodes. The UI composition graph shows
`Recipe -> IngredientSlot -> Product -> Allergen`; the ordered `RecipeStep`
chain is shown as a separate roadmap so the graph remains legible.

## Query contracts

### 1. Grounded GraphRAG

The query embedding retrieves candidates; Cypher then applies the declared-palm-oil and category constraints and expands evidence. `$breakfast_category_tags` is a reviewed fixture-derived allowlist and `$query_embedding` has length 768.

```cypher
MATCH (p:Product)
  SEARCH p IN (VECTOR INDEX product_embedding FOR $query_embedding LIMIT $candidate_count) SCORE AS score
WHERE NOT EXISTS {
  MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
}
MATCH (p)-[:IN_CATEGORY]->(c:Category)
WHERE c.tag IN $breakfast_category_tags
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
WHERE f.predicate IN ['brand', 'nutriscore_grade', 'declares_allergen']
OPTIONAL MATCH (f)-[:VALUE_NODE]->(value_node)
OPTIONAL MATCH (f)-[:ATTRIBUTED_TO]->(source_agent:Agent)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore,
       score, collect(DISTINCT b.tag) AS brands,
       collect(DISTINCT a.tag) AS declared_allergens,
       collect(DISTINCT {
         fact_id: f.id,
         predicate: f.predicate,
         value: coalesce(value_node.tag, f.value_text, toString(f.value_number)),
         source_field: f.source_field,
         source_url: s.url,
         captured_at: s.captured_at,
         source_agent: source_agent.id
       }) AS evidence
ORDER BY score DESC
LIMIT 5
```

“No declared palm oil” means no `en:palm-oil` relationship exists in this snapshot; it does not prove physical absence.

### 2. Text2Cypher

The primary path is schema-guided rather than unconstrained generation:

```text
question → LLM intent/slot plan (strict JSON schema)
         → slot normalization and bounds checks
         → allowlisted Cypher compiler
         → read-only validator → Neo4j EXPLAIN → read transaction
```

This keeps semantic interpretation in the model while preventing it from
inventing labels, properties, relationship directions or SQL-only clauses. A
strict direct generator remains a bounded compatibility fallback for questions
outside the compiled families; its output receives the same validator and
`EXPLAIN` gates.

The expected shape for the canonical structured question is:

```cypher
MATCH (b:Brand)<-[:MADE_BY]-(p:Product)
WHERE p.nutriscore_grade IN ['a', 'b']
  AND NOT EXISTS {
    MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
  }
WITH b, collect(DISTINCT p) AS products
WHERE size(products) >= 2
RETURN b.tag AS brand, size(products) AS product_count,
       [p IN products | p.code] AS product_codes
ORDER BY product_count DESC, brand
LIMIT 20
```

Before execution, print the exact generated query. The guard accepts one statement composed only of the explicit clause allowlist `MATCH`, `OPTIONAL MATCH`, `WHERE`, `WITH`, `UNWIND`, `RETURN`, `ORDER BY`, and `LIMIT`; requires a literal `LIMIT` from 1 to 50; and rejects semicolons, comments, `CALL`, `LOAD CSV`, administration commands, and every write clause, including Cypher 25 `INSERT` (`CREATE`, `INSERT`, `MERGE`, `SET`, `REMOVE`, `DELETE`, `DETACH`, `DROP`, `ALTER`, `GRANT`, `DENY`, `REVOKE`, `FOREACH`). It also allowlists the schema above. Run `EXPLAIN <query>` with the same parameters, then execute through `session.execute_read` with a short timeout. The validator is a demo safety layer, not a general Cypher sandbox.

### 3. Provenance audit

```cypher
MATCH (p:Product {code: $code})-[:HAS_FACT]->(f:Fact {predicate: 'declares_allergen'})
      -[:VALUE_NODE]->(a:Allergen {tag: $allergen_tag})
MATCH (f)-[:OBSERVED_IN]->(s:Source)
MATCH (f)-[:ATTRIBUTED_TO]->(g:Agent)
RETURN p.code AS code, a.tag AS declared_allergen, f.source_field AS source_field,
       s.url AS source_url, s.captured_at AS captured_at,
       s.off_last_modified_t AS source_modified_at,
       g.display_name AS source_agent,
       f.confidence AS confidence,
       f.confidence_kind AS confidence_kind
LIMIT 1
```

## Grounding and failure behavior

- Retrieval returns product codes, graph facts, and sources as structured context. A generated answer may mention only products and claims present in that context.
- Every displayed result includes product code; evidence-bearing results include source URL and capture time.
- If the LLM is unavailable, both presentation surfaces use the last reviewed canonical Cypher and a deterministic renderer over live Neo4j results. Cached text is never presented as newly queried evidence.
- If the vector service is unavailable, use the committed query vector only for the exact canonical prompt and label it as a fallback.
- Missing fields remain missing. Do not convert missing allergen or ingredient declarations into evidence of absence.

## Explicitly excluded

Cloud hosting, cloud Neo4j, a graph framework, an agent framework, a
multi-agent runtime, persistent memory, an ontology layer,
write-capable natural-language queries and background services remain outside
this release. The API and frontend are deliberately local presentation
adapters, not new sources of business logic.

A future voice surface may call the same narrow API contracts, but no voice
provider belongs inside the graph, retrieval or evidence layers. ElevenLabs and
ElevenLabs is the implemented speech I/O provider behind authenticated FastAPI
proxies. It receives audio or deterministic certified speech text, never graph
credentials or factual authority; the text UI remains the no-network fallback.
