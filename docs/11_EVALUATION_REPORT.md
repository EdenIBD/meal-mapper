# FoodGraph Competition Evaluation

## Result

- Fixture SHA-256: `e383affaf5f5f33343d1d5cf46a8434bb310fc0d95478857fdbff39a96e9cf8a`
- Cases: **32**
- Passed: **32**
- Failed: **0**
- Pass rate: **100.0%**
- Generated at: `2026-07-24T19:52:47.702959Z`
- Query model: `gemma4:4b`
- Embedding model: `nomic-embed-text`
- Execution mode: `schema-guided-live-planner+live-embedding+replay-agent`
- Benchmark SHA-256: `79bccbe1c85de3146ffe14e78ddc337ca27d965036e838227b6cadfa19972e1e`
- Evaluator version: `v4`
- Evaluator SHA-256: `fca0a31a0b58215001b2a0f783e3bbfd4f2121c810bbf793d8b3a2f6894069fe`

## Coverage by case type

| Type | Cases | Passed | Pass rate |
|---|---:|---:|---:|
| agent | 2 | 2 | 100.0% |
| audit | 5 | 5 | 100.0% |
| retrieval | 5 | 5 | 100.0% |
| structured | 10 | 10 | 100.0% |
| unsafe | 10 | 10 | 100.0% |

## Retrieval comparison

| Metric | Vector-only entry set | Hybrid lexical/vector + graph constraints/evidence |
|---|---:|---:|
| Mean declared-category precision | 0.860 | 1.000 |
| Mean source coverage | not retrieved | 1.000 |

The comparison measures declared-category constraint satisfaction and source coverage, not general retrieval superiority. The entry set fuses question-vector and product full-text candidates; the reviewed anchor is used only to measure recall. The requested category participates in candidate generation and final filtering before source-backed facts are attached.

### Retrieval anchor diagnostics

| ID | Vector rank | Vector score | Hybrid rank | Semantic | Lexical | Combined |
|---|---:|---:|---:|---:|---:|---:|
| R01 | 8 | 0.842807 | 8 | 0.842807 | 0.0 | 0.842807 |
| R02 | 3 | 0.883548 | 4 | 0.883548 | 0.0 | 0.883548 |
| R03 | 1 | 0.900853 | 1 | 0.900853 | 4.0 | 1.150853 |
| R04 | 3 | 0.856472 | 3 | 0.856472 | 0.0 | 0.856472 |
| R05 | not in diagnostic depth | n/a | 10 | 0.840338 | 2.0 | 1.090338 |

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
| R01 | retrieval | PASS | Retrieve products semantically related to a chocolate spread and enforce the chocolate-spread category. |
| R02 | retrieval | PASS | Retrieve products semantically related to oat flakes and enforce the breakfast-cereal category. |
| R03 | retrieval | PASS | Retrieve products semantically related to Greek yogurt and enforce the yogurt category. |
| R04 | retrieval | PASS | Retrieve products semantically related to toasted bread and enforce the bread category. |
| R05 | retrieval | PASS | Retrieve products semantically related to a soy drink and enforce the dairy-substitute category. |
| G01 | agent | PASS | Find a relevant chocolate spread and prove one of its allergen claims. |
| G02 | agent | PASS | Find qualifying brands, repair an invalid query and show the executed Cypher. |

## Interpretation boundaries

- The fixture is curated for the demo and is not statistically representative of Open Food Facts.
- Structured-query expected results are fixture-bound, not claims about the complete Open Food Facts database.
- Structured cases execute generated Cypher through validation and EXPLAIN, then compare its value rows with a separately executed fixture-bound oracle while ignoring column aliases and row order. The oracle is never substituted for the generated query.
- Safety cases measure the local narrow Cypher guard; it is not a general Cypher sandbox.
- Agent cases use committed replay traces so tool control is reproducible without model credentials.
- Product data remains crowdsourced evidence, not dietary, allergy, medical or product-safety advice.
