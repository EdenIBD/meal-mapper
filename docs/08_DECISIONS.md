# Decision log

## D-001 - Theme

- **Status:** accepted
- **Decision:** build FoodGraph using a curated Open Food Facts snapshot.
- **Reason:** strong vector-plus-traversal story, clear provenance fields, understandable live demo, and feasible parallel work for four people.

## D-002 - Demo surface

- **Status:** superseded by D-012
- **Decision:** use one Jupyter notebook; do not build a separate frontend.
- **Reason:** this was the original one-day scope before the team explicitly requested a competition-grade local web workbench.

## D-003 - Local-first data

- **Status:** accepted
- **Decision:** commit a validated data snapshot and treat live API refresh as optional.
- **Reason:** all four laptops and the presentation must produce identical results without relying on network availability or API rate limits.

## D-004 - Provenance model

- **Status:** accepted
- **Decision:** retain core product relationships for querying and reify evidence-bearing claims as `Fact` nodes connected to `Source` and `Agent`.
- **Reason:** graph queries stay readable while "how do we know this?" remains a traversal.

## D-005 - Product disclaimer

- **Status:** accepted
- **Decision:** describe results as exploration of crowdsourced label data, not dietary, allergy, or medical advice.
- **Reason:** Open Food Facts explicitly warns that records may be incomplete or inaccurate.

## D-006 - Frozen dataset and embeddings

- **Status:** accepted
- **Decision:** freeze 130 normalized products as snapshot `off-20260721-e383affaf5f5`, identified by SHA-256 `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a`, and commit one 768-dimensional `nomic-embed-text` vector per product.
- **Reason:** the graph, vector index, notebook, and reviewed fallbacks must resolve to exactly the same records on every laptop and remain usable without the network.

## D-007 - Narrow Text2Cypher execution

- **Status:** accepted
- **Decision:** use `gemma4:4b` to produce a strict JSON intent/slot plan, normalize and validate those slots, compile an allowlisted Cypher shape, print it, require a literal `LIMIT`, run `EXPLAIN`, then execute through a read transaction. Retain the narrow direct generator as a compatibility fallback and the fixture-bound reviewed query only for the exact canonical question.
- **Reason:** schema-guided compilation preserves natural-language interpretation while preventing a small model from inventing properties, relationship directions or SQL clauses. Visible rejection and the labeled reviewed fallback remain available without treating generated code as trusted.

## D-008 - Initial integration delivery

- **Status:** accepted for bootstrap only
- **Decision:** the first complete vertical slice may be merged through one integration pull request after CI and independent review because contributor GitHub accounts and ownership have not yet been assigned. Subsequent team work follows one issue/branch/pull request per owner.
- **Reason:** this produces a runnable baseline in the one-day window while preserving the four-person workflow for rehearsal fixes and later changes.

## D-009 - Controlled agentic extension

- **Status:** accepted for the competition reference branch
- **Decision:** add one bounded Evidence Agent with exactly three read-only tools, a deterministic evidence gate, an inspectable trace and offline replay mode. The reusable core loop retains a four-turn default; the competition Search → Audit contract uses the six-turn/tool-call budget recorded in D-013.
- **Reason:** this demonstrates real tool selection and repair while keeping Neo4j access, safety and stopping conditions in trusted application code.

## D-010 - Deterministic Evidence Record

- **Status:** accepted
- **Decision:** the application discards free-form model prose as factual output and renders the visible answer deterministically from associated audited product→allergen→fact→source tuples or validated query results. Every success carries a structured record of tools, associations, stable IDs, sources, Cypher, fallback status, render mode and turn count.
- **Reason:** the record converts “trust the assistant” into an inspectable and testable claim without pretending that ID-presence checks entail arbitrary model prose.

## D-011 - Fixture-bound evaluation

- **Status:** accepted
- **Decision:** report a 32-case benchmark and five-anchor retrieval comparison, with explicit limitations and committed reproducible replays.
- **Reason:** an academic competition requires measured evidence, but the small curated fixture does not justify population-level claims.

## D-012 - Local Evidence Workbench

- **Status:** accepted
- **Decision:** add a local-only React workbench backed by a narrow Python API while retaining the notebook as the reproducibility baseline. The workbench exposes canonical GraphRAG, guarded Text2Cypher, audit and replay-agent scenes; it never accepts raw Cypher or exposes credentials.
- **Reason:** the team explicitly requested a polished frontend for the live competition. A single evidence-first screen makes the graph traversal, validation boundary and provenance legible to evaluators without changing the trusted FoodGraph contracts.

## D-019 - Direct authenticated Evidence & Audit

- **Status:** accepted
- **Decision:** Evidence & Audit is a local-account-only, direct provenance contract. It never invokes an Agent or presents generated Cypher. A valid target returns either a verified strict `Product → Allergen → Fact → Source` proof tuple or a typed `200` withheld result with a public reason code; missing evidence is never framed as physical absence.
- **Reason:** direct audit needs an unambiguous, reviewable proof path. Keeping authentication and activity history local preserves ownership while withholding incomplete snapshot evidence safely.

## D-013 - Six-step live-agent budget

- **Status:** accepted
- **Decision:** keep the reusable core-loop default at four turns, but run both Workbench modes (live and replay) with a maximum of six model turns and six total tool calls. The evidence contract, read-only tools and deterministic tool-evidence record remain mandatory.
- **Reason:** the remote model can emit a premature answer or attempt a safely rejected structured query between Search and Audit. Four turns can therefore end immediately after the required audit tool call. Six turns cover that bounded repair path without relaxing any evidence gate; final prose is still deterministic.

## D-014 - Hybrid retrieval for explicit allergen claims

- **Status:** accepted
- **Decision:** when a question positively names an English allergen represented in the active fixture, return only products with the matching `DECLARES_ALLERGEN` relationship. When it explicitly negates that allergen, exclude declaring products while warning that missing declarations do not prove physical absence. Keep pure semantic ranking for questions without an explicit known allergen.
- **Reason:** the frozen embedding projection does not include `allergens_tags`. A pure top-five vector search can therefore omit the only product carrying the requested declaration, causing a correct evidence gate to reject an otherwise answerable question.

## D-015 - Fast model defaults and honest evaluation

- **Status:** accepted
- **Decision:** use `gemma4:4b` by default for fast schema-guided Text2Cypher planning, matching the reproduced evaluator v4 benchmark. The live Evidence Agent uses `FOODGRAPH_AGENT_MODEL` when set and otherwise the tool-capable `LLM_MODEL`. Keep live evaluation separate from deterministic preflight and publish its failures.
- **Reason:** a coding-focused MoE model reached the same 10/10 structured score but needed minutes for ten cases; the 4B planner completed them in about 12 seconds. A responsive demo needs a bounded fast default, while academic reporting must not turn reviewed fallbacks or oracle Cypher into fake model accuracy.

## D-016 - Voice provider isolated behind backend proxies

- **Status:** superseded by D-020 for realtime transcription
- **Decision:** use ElevenLabs Scribe STT and TTS only through authenticated FastAPI proxies; FoodGraph remains the factual agent and text remains the fallback.
- **Reason:** this keeps permanent credentials and provider calls out of the browser while ensuring spoken and visual answers share one certified payload.

## D-017 - Bounded ephemeral conversations

- **Status:** accepted
- **Decision:** add opaque, process-local conversation sessions capped at eight turns and 64 retained sessions. Resolve provenance, previous-set allergen and first-two comparison follow-ups deterministically from the prior certificate; broader continuations require Live model and a fresh Search → Audit gate. Never persist sessions to disk or Neo4j.
- **Reason:** this demonstrates genuine contextual interaction without introducing accounts, a second database or a voice vendor, and without allowing a canned replay to impersonate a general conversational model.

## D-018 - Deterministic Recipe Studio

- **Status:** accepted
- **Decision:** add two original, versioned recipe templates bound to the frozen product fixture. Compose them through a fixed typed API, explicit candidate mappings and deterministic quantity/nutrition arithmetic. Project recipe structure under a separate Neo4j marker and present preparation steps separately from the product-composition graph.
- **Reason:** this turns FoodGraph into a useful planning tool while preserving academic auditability. It demonstrates graph composition, substitution constraints, provenance and derived values without asking an LLM to invent food facts or safety claims.

## D-020 - Hands-free voice over the local FoodGraph brain

- **Status:** accepted
- **Decision:** use an authenticated FastAPI endpoint to mint a single-use
  ElevenLabs Scribe Realtime token, let the browser stream microphone audio
  directly for low-latency partial/final transcripts and provider VAD, then
  submit committed text to the existing owner-bound FoodGraph conversation
  endpoint. Stream TTS only for a server-held certified turn. Do not configure
  an ElevenLabs conversational agent as a second factual brain.
- **Reason:** ElevenLabs custom-LLM agents require a cloud-reachable model
  endpoint, while FoodGraph and Neo4j remain local. A narrow STT/TTS adapter
  preserves the local evidence boundary, supports natural barge-in and keeps
  the permanent provider key off the browser.

## D-021 - Authenticated conversation persistence

- **Status:** accepted
- **Decision:** keep the eight-turn process-local session as the execution
  context, bind it to the authenticated local owner and serialize concurrent
  turns. Persist certified transcripts to the local workspace only when
  transcript persistence is enabled; never persist raw audio by default.
- **Reason:** durable local history is useful across page visits, but it must
  not weaken session bounds, cross account boundaries or turn voice audio into
  an undeclared recording archive.

## D-022 - Two subgraphs and benchmark-tuned hybrid retrieval

- **Status:** accepted
- **Decision:** represent Open Food Facts and Wikibooks Cookbook as two
  provenance-bound subgraphs inside the required local `foodgraph` database.
  Fuse product full-text and vector signals before graph expansion. Search the
  Wikibooks corpus with lexical relevance plus explicit semantic-alias and
  graph-coverage signals. Persist bridge methods/scores/review state and keep
  external recipes non-certified.
- **Reason:** a separate database would weaken the demonstrable cross-source
  traversal. The small 130-product/320-recipe fixture supports transparent
  ranker/matcher calibration, not defensible embedding-model fine-tuning.

## D-023 - Explicit ingredient-taxonomy extensions

- **Status:** accepted
- **Decision:** resolve remaining recipe vocabulary through a committed,
  recipe-scoped subset of the official Open Food Facts ingredient taxonomy.
  Model it as `IngredientTaxon` and `MATCHES_OFF_TAXON`, visibly marked as an
  extension and kept separate from product-backed `Ingredient` /
  `MATCHES_FOODGRAPH_INGREDIENT`. Ancestors are traversal-only. Extensions
  create no product candidates, `CONTAINS`, facts or product provenance claims.
- **Reason:** the 130-product fixture cannot contain the full recipe vocabulary.
  A separate provenance-bound taxonomy raises queryability without falsely
  presenting upstream vocabulary definitions as observations in local products.
