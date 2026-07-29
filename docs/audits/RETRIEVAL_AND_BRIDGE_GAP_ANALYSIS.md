# Retrieval & Recipe-Bridge Gap Analysis

Investigates two numbers visible in the Workbench: the **Recipe Network bridge
coverage** (1,461 / 2,592 ingredient mentions linked, 316 / 320 recipes linked)
and the **Evaluation page's "Recorded vector baseline"** (3 / 5 retrieval
cases, 60.0%, cases R01 and R05 failing). All counts below were reproduced
directly against the committed fixture
(`data/fixtures/products.json`, `data/recipe_network/wikibooks-recipes.json`,
`data/evaluation/benchmark.json`) and the current code on `main`, not against
a live Neo4j instance — Part B lists hypotheses that still need a live rerun
to confirm, and says so explicitly.

## Summary

| Area | Status | Root cause | Confidence |
|---|---|---|---|
| Recipe ingredient bridge (1,131 unmatched) | Measured | (1) scraper parsing noise, (2) hard fixture-vocabulary ceiling, (3) small ambiguous-head gap | High — reproduced locally |
| Vector retrieval baseline (60%, R01/R05) | Partially measured | Stale/frozen benchmark report + likely embedding-text/query asymmetry | Medium — needs a live rerun to confirm |

---

## Part A — Recipe ingredient bridge (1,131 / 2,592 unmatched mentions)

### A.1 How the bridge works today

`src/foodgraph/recipe_network.py` links each Wikibooks ingredient string to an
existing `en:*` `Ingredient` tag through `_match_ingredient` ([recipe_network.py:177](../../src/foodgraph/recipe_network.py#L177)),
in three deterministic, non-ML channels:

1. `normalized-exact` — direct string match after normalizing plurals.
2. `reviewed-alias` — a **hardcoded 15-entry dictionary** (`_ALIASES`,
   [recipe_network.py:22](../../src/foodgraph/recipe_network.py#L22)). This is what the UI
   labels "reviewed semantic" — it is a curated lookup table, not an ML model.
3. `lexical-contained` — token-subset containment, with a deny-list for
   single-token ambiguous heads: `{"butter", "cream", "milk", "oil"}`
   (`_AMBIGUOUS_CONTAINED_TARGETS`, [recipe_network.py:53](../../src/foodgraph/recipe_network.py#L53)).

**There is no embedding or NLI involvement anywhere in this path.** The
93.8%-vs-56.4% intuition of "it must be the embeddings" does not hold here —
this bridge is pure regex/dictionary matching against the 130-product
fixture's own ingredient vocabulary.

### A.2 Root-cause breakdown (measured)

Reproduced by running `_match_ingredient` over every ingredient mention in
the committed corpus:

```
total mentions: 2592   matched: 1461   unmatched: 1131
unmatched mentions touching ambiguous heads (milk/butter/cream/oil): 62
```

The 1,131 unmatched mentions split into three distinct problems:

**1. Scraper parsing noise (fixable, zero risk).** The Wikibooks
ingredient-line splitter is cutting comma-separated prep instructions and
measurements into standalone fake "ingredients":

```
African Cabbage Stew        -> [..., 'onions', 'minced', 'celery', ...]
Beef Stock                  -> ['inch', 'lb beef marrow bones, sawn into 2-inch lengths', ...]
Chipotle BBQ Salmon Burgers -> ['inch', 'seafood seasoning', 'hamburger buns, split in half...', ...]
```

`minced` (40 occurrences), `diced` (34), `inch` (6), `garnish` (8), `cm` and
similar fragments are not ingredients at all — they are leftovers from lines
like *"2 cloves garlic, minced"* or *"beef bones, sawn into 2-inch lengths"*
being split on commas without recognizing prep-adjective/measurement
fragments. This is a **data-cleaning bug in the source scraper**
(`scripts/refresh_wikibooks_recipes.py`), upstream of the matcher entirely.
No amount of better matching fixes garbage input.

**2. Hard fixture-vocabulary ceiling (not fixable by matching, only by data
scope).** The fixture has only **405 unique `en:*` ingredient tags**, drawn
from 130 *packaged, branded* Open Food Facts products. Verified directly —
none of these exist as a tag anywhere in the fixture:

```
chicken   cumin   parsley   ginger   celery   coriander
thyme     beef    wine      pork     oregano  stock/broth
potato
```

Top unmatched-by-frequency: `chicken`(29), `cumin`(24), `parsley`(20),
`baking powder`(19), `ginger`(18), `potatoes`(17), `celery`(15),
`coriander`(15), `thyme`(15), `soy sauce`(12), `oil`(12), `pork`(12),
`oregano`(12), `beef`(11), `stock`(11), `broth`(10), `wine`(10).

These are whole-food staples (fresh produce, meat, dried spices) that a small
curated snapshot of packaged retail products structurally does not tag. **No
matching strategy — lexical, alias, embedding, or NLI — can link a Wikibooks
ingredient to a graph tag that does not exist.** This is the majority of the
1,131 and is a data-coverage ceiling, not an algorithm defect.

**3. Genuine disambiguation gap (small: 62 / 1,131 ≈ 5%).** The
`milk`/`butter`/`cream`/`oil` deny-list is where the "skimmed milk vs.
high-fat milk vs. almond milk" concern actually applies — but it is a small
slice of the total gap, not the dominant cause.

### A.3 What to fix, in order

1. **Fix the Wikibooks ingredient-line parser** in
   `scripts/refresh_wikibooks_recipes.py` so prep-adjective/measurement
   fragments (`minced`, `diced`, `inch`, `cm`, `garnish`, …) are merged into
   the adjacent ingredient or dropped, not emitted as standalone ingredients.
   Re-run the pinned-revision refresh and recommit
   `data/recipe_network/wikibooks-recipes.json`. Zero risk — touches only
   source data, not the matcher or the product fixture. Recovers a
   meaningful, currently-unknown fraction of the 1,131 for free (upper bound
   ≈ 40+34+6+8+... ≈ low hundreds across all similar fragment types, not just
   the top few shown above).
2. **Reorder the ambiguous-head fallback** in `_match_ingredient` so a
   qualified compound (`"skimmed milk"`, `"whole milk"`) is checked against a
   *more specific* tag (e.g. `en:skimmed-milk`) **before** ever falling back
   to the generic single-token ambiguous match, and only allow that fallback
   when the modifier is a **variant of the same substance** (skimmed / whole
   / low-fat) rather than a **different substance** (almond / soy / oat /
   coconut — already correctly blocked today). Still 100% deterministic, no
   ML, and directly targets the exact ambiguity concern raised — but note
   from A.2 it only affects ~62 of the 1,131 mentions.
3. **Expand `_ALIASES`** — 15 entries is very small. Audit the top unmatched
   names from A.2 against the 405 available tags for cases where a tag exists
   under a different surface form. This is manual curation, same "reviewed
   semantic" channel the docs already promise, just under-populated.
4. **Only if still wanted, as a curation aid — never at runtime:** run the
   existing `nomic-embed-text` pipeline once, offline, over the *unmatched*
   ingredient names and the 405 tag labels, rank nearest neighbors, and hand
   the candidate list to a human reviewer to promote into `_ALIASES` (channel
   `"semantic"`, `reviewed: true`) or reject. `RecipeNetworkCatalog` is
   explicitly documented as "no stage-time network"
   ([recipe_network.py:380](../../src/foodgraph/recipe_network.py#L380)), and the module docstring
   forbids "hid[ing] unreviewed bridge methods" — a live NLI/embedding call
   at match time would violate both. Note also that plain cosine similarity
   is a weak tool for exactly the skimmed/whole/almond-milk distinction this
   surfaced from (surface-similar phrases embed close together); step 2's
   rule-based compound-tag preference will outperform it for that specific
   case. Treat this step as background/low priority — steps 1–3 close most of
   the gap for a fraction of the effort.

### A.4 Explicitly out of scope

Do not add a live NLI/LLM call inside `_match_ingredient` or the import path.
It would violate the module's own determinism and "no stage-time network"
contract, and the project-wide exclusion of "an ontology layer" and
"write-capable natural-language queries" (`docs/02_ARCHITECTURE.md`,
"Explicitly excluded"). It would also silently promote unreviewed guesses
into graph facts, which the recipe boundary explicitly forbids ("must not …
hide unreviewed bridge methods or promote external recipes to certified
templates").

---

## Part B — Vector retrieval baseline (60.0%, R01 + R05 failing)

### B.1 How retrieval works today

Two independent code paths touch product vector search, and they are **not
the same code**:

- `src/foodgraph/retrieval.py` — the live runtime path used by the Workbench
  (`retrieve_grounded_context`, `retrieve_semantic_context`). Already hybrid:
  `SEARCH ... VECTOR INDEX product_embedding` unioned with
  `db.index.fulltext.queryNodes('product_lexical', ...)`, weighted by
  `LEXICAL_BOOST = 0.25` ([retrieval.py:17](../../src/foodgraph/retrieval.py#L17)).
- `src/foodgraph/evaluation.py::_run_retrieval_case` ([evaluation.py:94](../../src/foodgraph/evaluation.py#L94)) —
  the benchmark harness. It **re-implements its own near-duplicate Cypher**
  rather than calling the shared functions in `retrieval.py`. It already
  contains the same vector+lexical UNION and category filter — so the
  benchmark is not "vector-only" today either, contrary to what the metric
  name implies.

The `product_lexical` fulltext index covers both `p.name` and
`p.embedding_text` ([cypher/schema.cypher:87](../../cypher/schema.cypher#L87)), and
`embedding_text` is built by `build_embedding_text` ([retrieval.py:378](../../src/foodgraph/retrieval.py#L378))
as the product name followed by **raw, machine-formatted tag lists**, e.g.:

```
product: Poulain
brands: poulain
categories: en:breakfasts, en:chocolate-spreads, en:hazelnut-spreads, en:spreads, en:sweet-spreads, fr:pates-a-tartiner
ingredients: en:added-sugar, en:cocoa, en:cocoa-butter, en:cocoa-powder, en:dairy, ...
nutriscore: ...
```

The two current retrieval failures are:

| Case | Anchor | Product name | Category (present) |
|---|---|---|---|
| R01 | `16256163` | **"Poulain"** | `en:chocolate-spreads`, `en:hazelnut-spreads` |
| R05 | `3245411157944` | **"SOJA à la VANILLE"** | `en:dairy-substitutes`, `en:soy-based-drinks` |

Both anchor product **names are brand/marketing strings with zero
descriptive content** ("Poulain" is a brand; "SOJA à la VANILLE" doesn't say
"drink"). All the descriptive signal ("chocolate spread", "soy drink") lives
only in machine-formatted category tags, not in natural language.

### B.2 What "Recorded vector baseline: 60%" actually measures

The number on the Evaluation page is a **frozen report**
(`docs/11_EVALUATION_REPORT.md`, generated `2026-07-23T10:36:02Z`,
`query model: gemma3:4b`, `embedding model: nomic-embed-text`). The
Workbench's own banner says this explicitly: *"The recorded retrieval score
predates hybrid fusion... remains the reproducible vector-era baseline until
the benchmark is rerun."* That banner should be taken at face value — **this
number has not been reproduced against the current code**, and per B.1 the
evaluation harness already contains hybrid fusion logic today, so it's
unclear whether rerunning would change the result or confirm it. This needs
an actual rerun before drawing conclusions, not more code reading.

### B.3 Most likely contributing causes, ranked (need live confirmation)

1. **No query/document instruction prefixing for `nomic-embed-text`.**
   `scripts/generate_embeddings.py` and the live `_embed_question` path
   (`src/foodgraph/api.py:500`) call the embedding endpoint with raw text —
   no `search_query:` / `search_document:` prefix. `nomic-embed-text` is
   trained for **asymmetric retrieval** and documented to need exactly this
   prefixing to align long natural-language queries ("Retrieve products
   semantically related to a chocolate spread and enforce the
   chocolate-spread category.") with short structured documents. Without it,
   cosine similarity quality degrades, especially for long/instructional
   benchmark questions vs. terse tag-list documents — plausible primary
   cause, cheap to test.
2. **`embedding_text` uses raw tag slugs, not natural language.** `en:
   chocolate-spreads` and `en:hazelnut-spreads` are close to but not the same
   token sequence as "chocolate spread" in embedding space for a
   general-purpose text embedding model. Humanizing tags (already done for
   display via `_tag_label`-style logic in `recipe_network.py`) into the
   embedding text alongside the raw tags could improve semantic alignment
   without changing the graph contract.
3. **Evaluation/runtime drift risk.** Because `evaluation.py` duplicates
   Cypher instead of calling `retrieval.py`'s shared retrieval functions, any
   future tuning of the live path (lexical boost, candidate depth,
   normalization) silently stops being reflected in the benchmark. This is
   itself a bug independent of R01/R05's specific cause — it should be fixed
   regardless, so "the benchmark" and "the product" can't drift apart again.
4. **Small fixture, narrow candidate margins.** With only 130 products, a
   handful of other spread/beverage products competing for the same 10-slot,
   category-filtered result list can push one true anchor out even with a
   fusion boost — this needs the actual rank/score of the anchor within the
   candidate set to confirm or rule out, not more static reading.

### B.4 What to fix, in order

1. **Rerun `python scripts/run_competition_evaluation.py` against current
   `main`** before changing anything. This answers whether the 60% figure is
   even still accurate. Update `docs/11_EVALUATION_REPORT.md` either way —
   right now the Workbench is showing a number the code itself says may be
   stale.
2. **Instrument, don't just pass/fail.** Extend `_run_retrieval_case` (or a
   one-off diagnostic script) to log the anchor's actual rank and raw
   semantic/lexical score within the candidate set for R01/R05, even when it
   fails. Right now the report only says "absent" — it doesn't say "ranked
   14th" vs. "not in the candidate set at all," which changes the fix
   entirely (tuning depth/weights vs. an embedding-quality problem).
3. **Try `search_query:` / `search_document:` prefixing** for
   `nomic-embed-text` on both the question-embedding and product-embedding
   paths (this changes the committed `product_embeddings.json` artifact and
   requires regenerating it — a deliberate, reviewed step, not silent).
   Re-run the benchmark to measure the delta in isolation before combining
   with other changes.
4. **De-duplicate the retrieval Cypher**: have
   `evaluation.py::_run_retrieval_case` call the same functions in
   `retrieval.py` that the live Workbench uses, instead of maintaining a
   parallel implementation. This closes the drift risk in B.3.3 permanently,
   independent of whether it explains R01/R05.
5. Only after 1–4, consider humanizing `embedding_text` tag formatting
   (B.3.2) — it changes the embedding contract and the committed embeddings
   artifact, so it should be the last, most deliberate change, measured on
   its own.

---

## Appendix — how these numbers were reproduced

```bash
# Recipe bridge coverage (Part A)
python3 -c "
import json, re, sys
sys.path.insert(0, 'src')
from foodgraph.recipe_network import _match_ingredient, _normalized_name, _LEXICAL_MODIFIERS, _AMBIGUOUS_CONTAINED_TARGETS
products = json.load(open('data/fixtures/products.json'))
tags = {t for p in products for t in p.get('ingredients_tags', []) if t.startswith('en:')}
wb = json.load(open('data/recipe_network/wikibooks-recipes.json'))
# ... see chat history for the full script
"

# Retrieval anchors (Part B)
python3 -c "
import json
products = json.load(open('data/fixtures/products.json'))
by_code = {p['code']: p for p in products}
for code in ('16256163', '3245411157944'):
    print(by_code[code]['product_name'], by_code[code]['categories_tags'])
"
```

No live Neo4j instance or embedding endpoint was available in this
environment, so Part B's ranked causes are code-grounded hypotheses, not a
confirmed root cause — item B.4.1–B.4.2 must run before any fix in B.4.3 is
applied.
