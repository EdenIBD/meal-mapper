# Person 3 - Retrieval and Query

## Mission

Implement grounded product retrieval and safe natural-language-to-Cypher over the imported graph. The result is complete when the two canonical query flows return inspectable evidence, expose generated Cypher before execution, and still have a deterministic offline/model-outage fallback.

- **Issues:** `FG-007` through `FG-009`
- **Branch prefix:** `rag/`
- **Primary handoff:** tested retrieval/query functions and notebook-ready result objects to Person 4
- **Scope limit:** the three canonical questions only; no general agent framework, autonomous tool loop, or hidden query execution

## Ownership

| Owns | Proposed path |
|---|---|
| Embedding generation/upsert and vector lookup | `src/foodgraph/retrieval.py` |
| Offline embedding import CLI | `scripts/import_embeddings.py` |
| Graph expansion and compact context assembly | `src/foodgraph/retrieval.py` |
| Text2Cypher prompt, validation, `EXPLAIN`, and execution | `src/foodgraph/query.py` |
| Fixture-bound product vectors | `data/fixtures/product_embeddings.json` |
| Deterministic query/Cypher fallbacks | `data/fixtures/fallbacks.json` |
| Retrieval and grounding checks | `tests/test_retrieval.py` |
| Cypher safety checks | `tests/test_query_guard.py` |

Person 3 does not change the fixture/schema/import, create alternate graph labels, own provenance evaluation, or edit the final notebook. The only graph write allowed is the contracted `Product.embedding` property; all generated Cypher is read-only.

## Inputs and contracts

- Person 2 supplies the exact graph schema, a successfully imported fixture digest, the product embedding property, and an index with dimension `768`.
- Person 1 supplies the normalized text fields and stable product IDs. Embedding input is built deterministically from only those contracted fields.
- Retrieval returns a small serializable result object with: original question, candidate product IDs and scores, applied filters/traversal, compact evidence records, and source IDs/URLs. Person 4 must not need to parse printed text.
- Grounded answer input contains only facts returned by vector search plus graph traversal. Each product/fact in an answer must be traceable to a retrieved stable ID.
- Text2Cypher returns generated query text, parameters, validation result, `EXPLAIN` result, rows, and error/fallback status. The notebook displays the query before rows/answer.
- The validator rejects multiple statements, writes/schema/admin/procedure operations, and any query outside the documented read-only subset. Validation success is followed by Neo4j `EXPLAIN` before execution; neither check is optional.
- Model and endpoint values come from environment key names in `.env.example`; code never prints or persists credentials.

## One-day execution plan

### 0:00-0:30 - Contract lock

1. Confirm embedding property/index name and dimension with Person 2.
2. Confirm normalized embedding fields and known demo product IDs with Person 1.
3. Give Person 4 example shapes for retrieval and Text2Cypher results.

**Checkpoint C0:** one typed/example result for each flow is accepted by Person 4; no notebook-specific return format is added later.

### 0:30-2:00 - FG-007: embeddings and vector retrieval

1. Build deterministic product text from contracted non-null fields.
2. Generate 768-dimensional embeddings in stable product order and upsert only `Product.embedding` in bounded batches.
3. Verify vector length before writing and confirm the Neo4j index is `ONLINE`.
4. Commit `product_embeddings.json` with one validated vector per fixture product and implement `import_embeddings.py` so a fresh laptop can populate the graph without an endpoint.
5. Cache only the canonical query vector needed for the exact offline/model-outage demo prompt in `fallbacks.json`; include model/fixture metadata, not credentials.
6. Retrieve candidates for the canonical GraphRAG question with stable IDs and scores.

**Checkpoint C1:** vector retrieval returns relevant candidate IDs for the fixed fixture, or the deterministic cached query vector produces the same flow without an endpoint.

### 2:00-3:45 - FG-008: traversal and grounding

1. Expand candidates through only the relationships required for brand, ingredients, allergens, labels, Nutri-Score, palm-oil declaration, and evidence.
2. Apply filters with explicit unknown/null behavior; phrase negative results as “no declared marker in this snapshot.”
3. Assemble compact, deduplicated context with product/fact/source IDs.
4. Generate or deterministically format an answer that cites only retrieved IDs; reject or mark any unsupported claim.
5. Add tests asserting that every cited product/fact exists in the returned context.

**Checkpoint C2:** send Person 4 one complete serialized GraphRAG result for the canonical question.

### 3:45-5:45 - FG-009: safe Text2Cypher

1. Constrain the generation prompt to the accepted schema and canonical structured question.
2. Normalize fenced model output without changing query meaning; allow exactly one read-only statement.
3. Reject writes, schema/admin commands, unsafe procedures, multiple statements, and attempts hidden by case/comments/string tricks.
4. Run `EXPLAIN` with parameters after local validation and execute only if both gates pass.
5. Store one last-known validated canonical query as a deterministic fallback and clearly label when it is used.
6. Add positive and adversarial unit tests for the guard plus an integration check for the canonical query.

### 5:45-7:00 - Integration and speaking rehearsal

1. Rebase onto integrated `main`; recreate embeddings and run both canonical flows against the final fixture digest.
2. Pair with Person 4 to wire result objects into the notebook without moving logic into cells.
3. Rehearse the vector → traversal → evidence sequence and query → validator → `EXPLAIN` → rows sequence.

**Checkpoint C3:** `FG-007..009` pass online and with the endpoint disabled; Person 4 can render both flows without editing owned modules.

## Acceptance criteria

- [ ] Every committed and stored embedding has dimension `768`, matches the contracted model/fixture metadata/code set, and is attached to the correct stable product ID; import works with the endpoint disabled.
- [ ] Canonical vector retrieval returns candidates and graph expansion returns the fields/evidence needed by the answer.
- [ ] Every answer claim is supported by a product/fact/source ID in the retrieved context.
- [ ] Missing values and absence-of-declaration are not converted into safety, allergy, or medical claims.
- [ ] Generated Cypher and parameters are available for display before results.
- [ ] The guard rejects writes, schema/admin operations, unsafe procedures, and multiple statements; accepted queries pass `EXPLAIN` before execution.
- [ ] Both canonical flows have a clearly signaled deterministic fallback when the model endpoint is unavailable.
- [ ] No API key, password, endpoint credential, or secret appears in code, fallback artifacts, test output, or notebook results.

## Required checks

```bash
conda activate environment
python scripts/validate_fixture.py
python scripts/import_graph.py
python scripts/import_embeddings.py
python -m unittest tests.test_retrieval -v
python -m unittest tests.test_query_guard -v
python -m unittest discover -s tests -v
git diff --check
git status --short
```

Run the canonical flows once with the configured course/local endpoint and once with the endpoint unavailable. Record which fallback was exercised, without reporting environment values.

## Handoff contract

Person 3 gives Person 4:

1. merged commit SHA and fixture digest used for embeddings/fallbacks;
2. importable function names and example inputs/serializable outputs for both flows;
3. embedding model, dimension, property/index name, and index state;
4. canonical generated query, validator decision, `EXPLAIN` outcome, and deterministic expected row shape;
5. one complete retrieved-context/grounded-answer example;
6. instructions to force each fallback and any known nondeterminism.

Person 4 renders these result objects and may not duplicate retrieval, safety, or query logic in notebook cells. Schema or result-contract changes require a dedicated contract-change issue and rerunning all retrieval, guard, audit, and notebook checks; `FG-014` remains the release gate.

## Dependencies and fallback

- **Depends on:** Person 1 normalized fixture/text fields; Person 2 imported graph, vector property/index, and stable query schema; a compatible endpoint only for the primary generation path.
- **Blocks:** final notebook integration, grounded-answer evaluation, and the complete live rehearsal.
- **If the model endpoint is unavailable:** use the committed canonical query vector and validated Cypher/answer formatter; show that fallback status in the notebook.
- **If embedding dimensions differ:** stop before any write, report the mismatch, and use the agreed 768-dimensional model/fallback; do not recreate the index privately.
- **If generated Cypher fails validation or `EXPLAIN`:** show the rejection, then use the labeled last-known validated canonical query.
- **If vector relevance is weak:** tune only deterministic text composition/top-k against the canonical examples; do not add a new framework or model on demo day.

## Presentation role

From minute 2:15, present the vector candidates, graph traversal, evidence-backed answer, then the generated Cypher, guard, and `EXPLAIN`. Explicitly distinguish “no declared palm-oil marker” from proven absence. End with: **“That output is now the input contract for the next layer.”**
