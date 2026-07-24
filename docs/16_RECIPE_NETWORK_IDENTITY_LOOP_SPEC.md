# FoodGraph Recipe Network & Identity — Loop Spec

## Objective

Evolve FoodGraph from a fixture-only demonstrator into a local-first workspace:

- an external recipe network can be imported with source, licence and version;
- each user can own recipes, settings and saved work;
- every user-initiated Ground, Query, Audit, Agent, recipe or future voice action can be retained as a concise activity record;
- generated recipes are drafts until their owner explicitly publishes them.

## Decisions locked for this iteration

| Decision | Choice |
| --- | --- |
| Recipe source | External, provenance-first; the first importer contract targets Wikimedia Cookbook exports. |
| Attribution | Visible in product UI and preserved on each imported recipe/version. |
| Identity | Local account per laptop, persisted in the local `foodgraph` Neo4j database. No cloud identity or OAuth in this iteration. |
| Password storage | Salted PBKDF2-HMAC-SHA256 verifier; no plaintext passwords or recoverable password field. |
| Session | Opaque random token in a same-site `HttpOnly` cookie; only its SHA-256 digest is stored. |
| User content | A user owns draft/published recipe versions, settings and a chronological activity journal. |
| LLM recipes | Search/adapt and generate may create a draft only. Publishing is an explicit owner action. |
| Voice | Provider-neutral data contract now; no ElevenLabs/Onlim account, key or audio capture is added before a provider is chosen. |

## Graph model

```mermaid
graph LR
  User -->|HAS_SETTINGS| UserSettings
  User -->|OWNS| UserRecipe
  UserRecipe -->|HAS_VERSION| UserRecipeVersion
  UserRecipeVersion -->|USES| IngredientConcept
  RecipeVersion -->|USES| IngredientConcept
  IngredientConcept -->|MATCHES_FOODGRAPH_INGREDIENT| Ingredient
  Product -->|CONTAINS| Ingredient
  RecipeVersion -->|SOURCED_FROM| RecipeSource
  User -->|PERFORMED| Interaction
  User -->|HAS_SESSION| AuthSession
```

`RecipeVersion` is reserved for imported/public recipes. `UserRecipeVersion` is private by default and may reference the same `IngredientConcept` bridge, rather than copying FoodGraph products. This keeps product selection dynamic and prevents one separate database per recipe.

## API contract for this increment

- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `PUT /api/auth/settings`
- `GET/POST /api/me/recipes`, `PUT /api/me/recipes/{id}`, `POST /api/me/recipes/{id}/publish`
- `GET /api/me/activity`
- `GET /api/external-recipes?q={text}&diet={source-tag}&limit={1..50}&offset={n}`

Existing anonymous Ground, Query, Audit and Agent flows remain available. When a local user is signed in, the API records a compact activity event after a successful request.

## Non-goals for this increment

- no bulk scrape or unreviewed recipe dump is silently imported;
- no external account/OAuth flow;
- no audio vendor integration or credential storage;
- no claim that a generated recipe is nutritionally or allergen safe.

## Stop conditions

Stop and surface an error instead of writing if the target is not the local `foodgraph` database, a user does not own a recipe, a recipe is invalid, or a session is invalid/expired. All graph writes use deterministic IDs or `MERGE`/`CREATE` transactions and are additive.

## Verification

1. Unit/API tests prove password verification, session revocation, ownership and draft-to-published transition.
2. Schema application is additive and idempotent against `foodgraph`.
3. Existing 133-test FoodGraph preflight remains green.
4. Browser verifies sign-up, sign-in, settings, a saved draft, a published recipe and the activity journal at desktop and mobile widths.

## Implementation status — 24 July 2026

This increment is implemented locally.

- The local `foodgraph` database received only additive constraints and indexes for identity, user content, interactions and the Recipe Network.
- `IdentityStore` persists a salted password verifier, opaque session digest, user settings, owned recipe versions and a compact activity journal. It does not retain a plaintext password, provider secret or raw model trace.
- The release includes a hash-validated offline snapshot of 320 English
  Wikibooks Cookbook recipes. The optional refresh uses the official MediaWiki
  API; each row retains page ID, revision ID, immutable revision URL, retrieval
  time, licence and source URL.
- The idempotent importer creates 320 `ExternalRecipe` nodes, 320 version
  nodes, 733 normalized ingredient concepts and 2,596 version-scoped `USES`
  relationships. Matcher v3 records normalized-exact and conservative lexical
  channels plus reviewed semantic aliases: 303 concepts and 1,589 ingredient
  occurrences are linked, and 317/320 recipes have at least one path to a
  FoodGraph ingredient. Every non-exact link exposes method, score and review
  state; unmatched text remains visible.
- Recipe Studio searches all 320 external recipes alongside the four
  FoodGraph composition templates. External results show ingredient coverage,
  source-listed diet categories and attributed source links, but are not
  presented as nutrition-calculable templates.
- The **My workspace** route provides account creation/sign-in, local preference storage, draft creation, an explicit publish action and history. Voice settings are provider-neutral placeholders until a provider and credentials are chosen.
- Verification is reported from the current run rather than frozen here: preflight, frontend typecheck/build, live Neo4j smoke, notebook execution and desktop/mobile browser checks must all pass before handoff.

The next deliberate increment is a real recipe editor that can adapt an
external recipe into a private draft. LLM recipe generation remains draft-only;
Wikibooks rows never inherit certified nutrition or dietary-suitability claims.
