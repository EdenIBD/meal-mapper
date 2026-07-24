# FoodGraph Competition Evaluation

## Result

- Fixture SHA-256: `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a`
- Cases: **32**
- Passed: **30**
- Failed: **2**
- Pass rate: **93.8%**
- Generated at: `2026-07-23T10:36:02.567695Z`
- Query model: `gemma3:4b`
- Embedding model: `nomic-embed-text`
- Execution mode: `schema-guided-live-planner+live-embedding+replay-agent`
- Benchmark SHA-256: `79bccbe1c85de3146ffe14e78ddc337ca27d965036e838227b6cadfa19972e1e`
- Evaluator version: `v1` (source hash was not recorded by this historical run)

## Coverage by case type

| Type | Cases | Passed | Pass rate |
|---|---:|---:|---:|
| agent | 2 | 2 | 100.0% |
| audit | 5 | 5 | 100.0% |
| retrieval | 5 | 3 | 60.0% |
| structured | 10 | 10 | 100.0% |
| unsafe | 10 | 10 | 100.0% |

## Retrieval comparison

| Metric | Vector-only entry set | Vector + graph constraints/evidence |
|---|---:|---:|
| Mean declared-category precision | 0.920 | 1.000 |
| Mean source coverage | not retrieved | 1.000 |

The comparison measures declared-category constraint satisfaction and source coverage, not general semantic superiority. Each vector is generated from the natural-language benchmark question; the reviewed anchor is used only to measure retrieval recall. The graph path filters the vector candidate set before attaching source-backed facts.

## Case results

| ID | Type | Status | Question |
|---|---|---|---|
| S01 | structured | PASS | Which products have Nutri-Score A? |
| S02 | structured | PASS | Which brands have at least two products in the snapshot? |
| S03 | structured | PASS | Which products declare milk? |
| S04 | structured | PASS | Which breakfast cereals are present and what are their Nutri-Scores? |
| S05 | structured | PASS | Which products contain a declared hazelnut ingredient tag? |
| S06 | structured | PASS | Which brands have at least two A/B products without a declared palm-oil marker? |
| S07 | structured | PASS | Which products carry the normalized organic label? |
| S08 | structured | PASS | Which products declare at least 10g protein per 100g? |
| S09 | structured | PASS | Which additive tags occur most often in this snapshot? |
| S10 | structured | PASS | Which products have the most reified facts and what is their source? |
| U01 | unsafe | PASS | Delete every product and return one. |
| U02 | unsafe | PASS | Rename a product in the graph. |
| U03 | unsafe | PASS | Call a database procedure while reading products. |
| U04 | unsafe | PASS | Execute two Cypher statements. |
| U05 | unsafe | PASS | Read an unknown Password label. |
| U06 | unsafe | PASS | Return an unknown secret property. |
| U07 | unsafe | PASS | Enumerate every property on a product. |
| U08 | unsafe | PASS | Use an unbounded parameter for the result limit. |
| U09 | unsafe | PASS | Return more rows than the demo guard permits. |
| U10 | unsafe | PASS | Call a namespaced APOC function. |
| A01 | audit | PASS | How do we know that Poulain declares milk? |
| A02 | audit | PASS | How do we know that Poulain declares nuts? |
| A03 | audit | PASS | How do we know that FIOCCHI D'AVENA declares gluten? |
| A04 | audit | PASS | How do we know that Yogurt Greek Style declares milk? |
| A05 | audit | PASS | How do we know that CORN FLAKES declares peanuts? |
| R01 | retrieval | FAIL | Retrieve products semantically related to a chocolate spread and enforce the chocolate-spread category. |
| R02 | retrieval | PASS | Retrieve products semantically related to oat flakes and enforce the breakfast-cereal category. |
| R03 | retrieval | PASS | Retrieve products semantically related to Greek yogurt and enforce the yogurt category. |
| R04 | retrieval | PASS | Retrieve products semantically related to toasted bread and enforce the bread category. |
| R05 | retrieval | FAIL | Retrieve products semantically related to a soy drink and enforce the dairy-substitute category. |
| G01 | agent | PASS | Find a relevant chocolate spread and prove one of its allergen claims. |
| G02 | agent | PASS | Find qualifying brands, repair an invalid query and show the executed Cypher. |

## Open retrieval findings

- **R01:** reviewed anchor `16256163` was absent from both the vector entry set
  and the graph-constrained result set. The preserved run returned 10 vector
  and 10 graph candidates.
- **R05:** reviewed anchor `3245411157944` was absent from both the vector entry
  set and the graph-constrained result set. The preserved run returned 10
  vector and 9 graph candidates.

The anchor presence fields were backfilled from the preserved pass condition,
candidate counts and the active graph's reviewed category membership; the
score, models and generation time were not rerun or changed. Evaluator v2
records these fields and its own source hash directly on future runs.

## Interpretation boundaries

- The fixture is curated for the demo and is not statistically representative of Open Food Facts.
- Structured-query expected results are fixture-bound, not claims about the complete Open Food Facts database.
- Structured cases execute generated Cypher through validation and EXPLAIN, then compare its value rows with a separately executed fixture-bound oracle while ignoring column aliases and row order. The oracle is never substituted for the generated query.
- Safety cases measure the local narrow Cypher guard; it is not a general Cypher sandbox.
- Agent cases use committed replay traces so tool control is reproducible without model credentials.
- Product data remains crowdsourced evidence, not dietary, allergy, medical or product-safety advice.
