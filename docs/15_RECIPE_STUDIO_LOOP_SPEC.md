# Recipe Studio Loop Spec

## Objective

Add a useful, auditable recipe workflow on top of the frozen FoodGraph
snapshot. A user chooses a recipe template, serving count and optional declared
allergen markers to avoid. FoodGraph selects only explicitly mapped products,
calculates label-based nutrition deterministically and exposes the recipe,
ingredient, product, allergen and preparation-step graph.

## User contract

Recipe Studio must:

1. offer at least two original, fixture-bound recipe templates;
2. scale ingredient quantities for 1-12 servings;
3. allow one explicit product choice per ingredient slot;
4. prefer mapped products that do not declare an excluded marker;
5. show a visible conflict when every mapped option declares an excluded marker;
6. calculate nutrition as `quantity_g / 100 × product_value_100g`, summing
   unrounded values before display rounding;
7. keep unavailable nutrients `null` and display coverage instead of inventing
   a value;
8. display ordered preparation steps separately from the product-composition
   graph;
9. attach the recipe fixture and every selected Open Food Facts product source;
10. retain the wording “not declared in this snapshot”; it must never claim
    allergen absence, dietary safety or medical suitability.

## Architecture

```mermaid
flowchart LR
    RF["Versioned recipe bundle"] --> RV["Canonical JSON and hash validation"]
    PF["Frozen product fixture"] --> RV
    RV --> RI["Idempotent recipe projection"]
    RI --> N["Neo4j foodgraph"]
    UI["Recipe Studio"] --> API["Typed fixed-shape API"]
    API --> RS["Deterministic RecipeService"]
    RS --> PF
    RS --> UI
    N --> UI
```

The composition service reads the validated committed fixtures. The optional
local model may name the recipe, choose only from the supplied product
candidates and write a short preparation plan. Product codes, quantities,
nutrition totals, declared markers and evidence are validated or calculated by
the deterministic service; the model cannot invent products or facts. When the
local model is unavailable, the same request uses a reviewed offline fallback.
Neither route accepts Cypher.

### Graph extension

```mermaid
flowchart LR
    R["Recipe"] -->|"REQUIRES"| S["IngredientSlot"]
    S -->|"MAY_USE"| P["Product"]
    R -->|"HAS_STEP"| T["RecipeStep"]
    T -->|"NEXT"| T2["RecipeStep"]
    T -->|"USES_INGREDIENT"| S
    T -->|"USES_TOOL"| U["Tool"]
    R -->|"HAS_FACT"| F["Fact"]
    F -->|"OBSERVED_IN"| SRC["Recipe source"]
```

The existing product subgraph remains authoritative for product facts,
nutriments, images and Open Food Facts provenance. Recipe nodes use the separate
`foodgraph-recipe-studio` project marker so reset and count checks cannot confuse
recipe facts with the captured Open Food Facts graph.

## API contract

- `GET /api/recipes` returns the template catalog.
- `POST /api/recipes/generate` accepts a 3–500 character brief, one supported
  recipe style, a bounded serving count and declared-marker exclusions. It
  returns the same audited shape as deterministic composition plus generation
  provenance (`local-model` or `reviewed-fallback`).
- `POST /api/recipes/{recipe_id}/compose` accepts:

```json
{
  "servings": 2,
  "selections": {
    "protein": "3245412542862"
  },
  "excluded_declared_allergens": ["en:soybeans"]
}
```

The response includes selected products, candidate options, quantities, ordered
steps, nutrition totals and per-serving values, graph nodes/edges, sources,
gate states, conflicts and boundary warnings.

## Workspace contract

Recipe Studio has a secondary navigation rail with three distinct tasks:

- **Create recipe** — free-form brief, style (`balanced`, `high-protein`,
  `high-fibre`, `low-sugar`, `plant-based`, `vegetarian`, `quick`), servings
  and declared-marker filters;
- **My recipes** — private, versioned drafts with a complete ingredient and
  preparation view;
- **Source library** — attributed Wikibooks references that open at their
  original source and are never presented as generated FoodGraph recipes.

Saving remains explicit: a user confirms the generated result before a private
draft is created.

## Stop condition

The loop is complete when:

- canonical recipe and product fixture validation passes;
- recipe import is idempotent and existing product/fact counts remain unchanged;
- exact nutrition, scaling, substitution, conflict and missing-value tests pass;
- catalog, compose and bounded-generate API routes pass;
- TypeScript and the production frontend build pass;
- browser checks pass at 1280 px, 768 px and 375 px with no console errors,
  page-level horizontal overflow, clipped prompt text or overlapping controls;
- Create, My recipes and Source library remain usable on desktop and mobile;
- a saved draft survives an idempotent fixture/recipe-network reimport;
- product images, source links, preparation roadmap and graph are visible;
- the setup, architecture, data, test and decision documentation is current.

## Non-goals

- medical, allergy or dietary recommendations;
- product codes, nutrition or evidence invented by a model;
- claims that mapped product options are nutritionally or culinarily equivalent;
- pantry inventory, shopping accounts or collaborative editing;
- nutrition derived from missing label values;
- writes issued by Text2Cypher or by an LLM.
