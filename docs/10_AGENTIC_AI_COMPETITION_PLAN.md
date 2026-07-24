# Competition extension: Knowledge Graphs + controlled Agentic AI

## Decision

Knowledge Graphs remains the scientific core. Agentic AI is a small control
layer that chooses among existing graph capabilities; it does not replace the
graph, invent facts or receive direct database access.

## What changes

The original notebook chooses the route in advance. The Evidence Agent may
choose, in at most four model steps, among exactly three read-only tools:

1. `foodgraph_search_products` — vector candidates, graph constraints, facts
   and sources;
2. `foodgraph_query_graph` — one visible Cypher candidate, narrow validation,
   `EXPLAIN`, then a read transaction;
3. `foodgraph_audit_claim` — a `Product -> Fact -> Source/Agent` provenance
   traversal.

The Python application owns the trusted registry. The model sees JSON schemas
and observations only. It cannot access the driver, filesystem or arbitrary
Python.

```mermaid
flowchart LR
    Q["Fixed user question"] --> A["Bounded Evidence Agent"]
    A --> S["Search tool"]
    A --> C["Safe Cypher tool"]
    A --> P["Audit tool"]
    S --> G["Deterministic evidence gate"]
    C --> G
    P --> G
    G -->|"pass"| E["Deterministic answer + Evidence Record"]
    G -->|"missing evidence"| A
```

## Research contribution

FoodGraph returns a deterministic tool-evidence answer and a machine-readable Evidence Record. The
record preserves the immutable question, successful tools, associated product→allergen→fact→source tuples,
source URL and capture time, executed Cypher, fallback status, answer mode and turn count.
The model may choose tools, but its free-form prose is not presented or certified as factual output.

## Two demonstrable agent behaviors

### Search then audit

The first tool returns a reviewed product and allergen. Those stable IDs become
arguments for the audit tool. Only after the fact and source are present may
the answer finish.

### Reject then repair

The model first proposes read-only Cypher without a literal `LIMIT`. The query
tool returns a rejection and repair hint. The next proposal must preserve the
same natural-language question. It executes only after validation and
`EXPLAIN` pass.

Both scenarios have committed replay files. Replay mode proves control flow
without internet or model credentials; live mode uses an existing
OpenAI-compatible client.

## Evaluation design

The fixture-bound benchmark has 32 reviewed cases:

| Type | Count | What it tests |
|---|---:|---|
| Structured graph questions | 10 | exact result digest and successful `EXPLAIN` |
| Unsafe Cypher | 10 | deterministic rejection |
| Provenance audit | 5 | exact fact, URL and capture time |
| Retrieval comparison | 5 | vector entry set versus graph-constrained evidence set |
| Agent replay | 2 | tool order, repair and deterministic Evidence Record |

The current honest live-model run is 32/32. Unsafe queries, exact provenance
audits and committed agent replays pass 17/17; hybrid retrieval passes 5/5; the
schema-guided 4B Text2Cypher planner passes 10/10 exact semantic cases. On five
reviewed category anchors, mean declared-category precision changes from 0.860
in the vector-only entry set to 1.000 after hybrid candidate fusion and graph
constraints; source coverage is 1.000. This is not a claim of general semantic
superiority: the fixture is curated and small.

## Explicit boundaries

- no write-capable agent tool;
- no direct model-to-Neo4j connection;
- no multi-agent theatre, long-term memory, MCP or cloud dependency;
- no claim that missing declarations prove physical absence;
- no medical, dietary, allergy or product-safety advice;
- the Cypher guard is a narrow demo guard, not a general sandbox;
- the benchmark is fixture-bound, not statistically representative.

## Definition of done

The extension is done only when unit tests, artifact validation, Neo4j smoke,
the 32-case evaluation executes and publishes all failures, and the offline notebook execution passes; the competition deck
shows measured results and limitations; and each workstream tutorial can be
followed independently from a clean branch.
