# Live demo script

Target duration: 8-10 minutes. The entire demo runs from the committed fixture and local Neo4j. Network access is optional.

## Pre-demo freeze

- Check out the tagged demo commit.
- Confirm `.env` exists locally and is ignored by Git.
- Start the local Neo4j instance and confirm database `foodgraph` is online.
- Run fixture validation, import, unit checks, and the notebook once.
- Restart the kernel and clear transient debug output.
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

Show, in order:

1. the query embedding;
2. vector candidates;
3. the traversal and filters;
4. the compact retrieved subgraph;
5. the grounded answer with product IDs and sources.

Do not claim that "no declared palm oil" proves absence. Say that the snapshot contains no declared palm-oil marker for that product.

### 4:30-6:15 - Natural language to Cypher (P3)

Ask:

> Which brands have at least two products with Nutri-Score A or B and no declared palm-oil marker in this snapshot?

Print the generated Cypher before presenting results. Show the read-only validator and `EXPLAIN` result. Point out one manual check: null handling for missing Nutri-Score or palm-oil data.

### 6:15-7:30 - Audit trail (P4)

Choose one returned product/allergen claim and ask:

> How do we know this product declares this allergen?

Show the traversal from product to reified fact, source, source-community agent, source field, captured time, and confidence. Explain that contributor identifiers are deliberately excluded because this snapshot does not prove field-level authorship. Distinguish extraction confidence from objective truth.

### 7:30-8:30 - Evaluation and close (P4)

Show the three canonical checks and their pass/fail state:

- grounded result exists in retrieved context;
- generated query is visible and read-only;
- audit query returns source and time.

Close with the boundary: a small, inspectable graph is more trustworthy than a large opaque demo.

## Failure playbook

| Failure | Immediate fallback |
|---|---|
| Internet unavailable | Use committed fixture; skip refresh entirely |
| LLM endpoint unavailable | Use cached query vector and deterministic response assembled from retrieved records |
| Text2Cypher generation or validation fails | Show the rejection reason, then load the fixture-bound reviewed Cypher from `data/fixtures/fallbacks.json`, validate, `EXPLAIN`, and run it read-only |
| Neo4j database missing | Run the documented idempotent import against `foodgraph` |
| Vector index still populating | Wait for `ONLINE`; use the canonical structural query while it completes |
| Presenter laptop fails | Continue from a second laptop on the same tagged commit and fixture hash |

## Presenter handoff sentence

Each presenter ends with: "That output is now the input contract for the next layer." This makes the four contributions read as one system, not four unrelated mini-projects.
