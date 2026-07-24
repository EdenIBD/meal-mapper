# Live presentation

`FoodGraph_Live_Demo.pptx` is the editable seven-slide framing deck for the
original 8-10 minute FoodGraph presentation.

`FoodGraph_Competition_Demo.pptx` is the ten-slide competition deck. It adds
the controlled Evidence Agent, visible query repair, a deterministic Evidence
Record, the fixture-bound 32-case benchmark, and interpretation boundaries
while preserving the original visual system.

Use slides 1-4 to introduce the problem, data, and three guarantees. Switch to `notebooks/foodgraph_demo.ipynb` for the live GraphRAG, Text2Cypher, and provenance flow. Return to slides 5-7 only if you need to explain the query guard, summarize the audit trail, or close.

Both decks use only committed FoodGraph evidence. The competition deck uses
the generated values in `evaluation/reference_results.json`: 32/32 passing
cases (unsafe 10/10, audit 5/5, agent 2/2, hybrid retrieval 5/5, structured 10/10),
0.920 to 1.000 declared-category constraint precision on five reviewed
anchors, and 1.000 graph-result source coverage. This is an honest live-model
result, not a claim that all natural-language questions currently pass.

`FoodGraph_Competition_Demo.pptx.inspect.ndjson` is committed beside the deck
so the release validator can reject stale benchmark claims automatically.

## Interactive presentation

`foodgraph-live-presentation.html` now launches the offline prebuilt
**Inside the Evidence** experience. See `README-DEMO.md` for launch controls,
fallbacks, safety boundaries and rehearsal instructions.
