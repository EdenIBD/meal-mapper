# Live demo script

Target duration: 10-12 minutes. The entire demo runs from the committed fixture and local Neo4j. Network access is optional.

## Pre-demo freeze

- Check out the tagged demo commit.
- Confirm `.env` exists locally and is ignored by Git.
- Start the local Neo4j instance and confirm database `foodgraph` is online.
- Run fixture validation, import, unit checks, and both presentation surfaces once.
- Start `python scripts/run_web_demo.py`, open `http://127.0.0.1:5173`, and keep the notebook ready as the executable reference/fallback.
- Keep deterministic fallback answers available for model-generation cells.
- Disable any live data refresh cell by default.

## Speaking sequence

### 0:00-1:00 - Problem and promise (P4)

Show the three guarantees:

1. answer from retrieved product evidence;
2. show the Cypher used for structured questions;
3. trace claims back to source and time.

State the disclaimer: Open Food Facts is crowdsourced label data, not allergy or nutritional advice.

### 1:00-2:15 - Data and graph (P1 + P2)

P1 shows the committed snapshot metadata: product count, capture time, source URL, validation result, and fixture hash.

P2 shows the minimal schema and one product neighborhood. Explain why allergens, ingredients, labels, categories, brands, and sources are relationships rather than prompt text.

### 2:15-4:30 - Grounded GraphRAG (P3)

Ask:

> Find breakfast products similar to a chocolate-hazelnut spread with no declared palm-oil marker in this snapshot; show allergens, brand, Nutri-Score, and evidence.

Use the Workbench `Ground` scene and show, in order:

1. the query embedding;
2. vector candidates;
3. the traversal and filters;
4. the compact retrieved subgraph;
5. the grounded answer with product IDs and sources.

Do not claim that "no declared palm oil" proves absence. Say that the snapshot contains no declared palm-oil marker for that product.

### 4:30-6:15 - Natural language to Cypher (P3)

Ask:

> Which brands have at least two products with Nutri-Score A or B and no declared palm-oil marker in this snapshot?

Use the `Query` scene. Show the generated candidate before the executed query, the read-only validator and `EXPLAIN` result. If the candidate is rejected, explain why the reviewed fallback is visibly labeled rather than silently substituted.

### 6:15-7:30 - Audit trail (P4)

Choose one returned product/allergen claim in the `Audit` scene and ask:

> How do we know this product declares this allergen?

Show the traversal from product to reified fact, source, source-community agent, source field, captured time, and confidence. Explain that contributor identifiers are deliberately excluded because this snapshot does not prove field-level authorship. Distinguish extraction confidence from objective truth.

### 7:30-9:15 - Evidence Agent (P3 + P4)

Run the `Agent` scene in **Live model** mode. Show that the first tool's stable IDs
become the second tool's allowed audit target and that the application deterministically renders an Evidence Record from the exact audited association. If the live model is unavailable, switch visibly to the committed search→audit replay. Show that the first tool's stable IDs
still become the second tool's arguments in the replay.
Briefly show the rejected missing-`LIMIT` query and its successful repair.

### 9:15-10:30 - Evaluation and close (P4)

Show the honest fixture-bound 32/32 live-model result and the five reviewed retrieval anchors:

- unsafe Cypher, provenance audit and replay-agent cases: 17/17;
- schema-guided generated structured queries: 10/10 exact semantic matches with `gemma4:4b` planning;
- hybrid retrieval anchors: 5/5;
- vector-only declared-category precision: 0.860;
- hybrid lexical/vector + graph constraint precision: 1.000;
- graph result source coverage: 1.000.

Say explicitly that this is a curated fixture comparison, not a population or
general-semantic claim.
State that the canonical Query demo remains usable because a rejected candidate
is shown before a separately reviewed, validated and labeled fallback executes.

Close with the boundary: a small, inspectable graph is more trustworthy than a large opaque demo.

## Failure playbook

| Failure | Immediate fallback |
|---|---|
| Internet unavailable | Use committed fixture; skip refresh entirely |
| LLM endpoint unavailable | Restart with `python scripts/run_web_demo.py --offline`; use cached query vector and deterministic response assembled from retrieved records |
| Text2Cypher generation or validation fails | Show the rejection reason, then load the fixture-bound reviewed Cypher from `data/fixtures/fallbacks.json`, validate, `EXPLAIN`, and run it read-only |
| Neo4j database missing | Run the documented idempotent import against `foodgraph` |
| Vector index still populating | Wait for `ONLINE`; use the canonical structural query while it completes |
| Workbench fails | Continue from the already verified notebook on the same fixture and explain that both surfaces call the same Python services |
| Presenter laptop fails | Continue from a second laptop on the same tagged commit and fixture hash |

## Presenter handoff sentence

Each presenter ends with: "That output is now the input contract for the next layer." This makes the four contributions read as one system, not four unrelated mini-projects.
