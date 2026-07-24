# Team reconstruction tutorials

These tutorials let four contributors rebuild the reference implementation as
separate, reviewable branches after the complete local reference is accepted.
They describe workstreams, not people; names are assigned only after the team
chooses responsibilities.

## Dependency order

```mermaid
flowchart LR
    W1["W1 Data + evaluation contracts"] --> W2["W2 Graph + provenance"]
    W1 --> W3["W3 Retrieval + Evidence Agent"]
    W2 --> W3
    W2 --> W4["W4 Notebook + demo + release"]
    W3 --> W4
```

| Workstream | Primary output | Tutorial |
|---|---|---|
| W1 | frozen data, validators and benchmark contract | [Data and evaluation](WORKSTREAM_1_DATA_EVALUATION.md) |
| W2 | Neo4j schema, import, vectors and provenance | [Graph and provenance](WORKSTREAM_2_GRAPH_PROVENANCE.md) |
| W3 | GraphRAG, safe query tools, agent loop, bounded session core and certificate | [Retrieval and agent](WORKSTREAM_3_RETRIEVAL_AGENT.md) |
| W4 | Workbench conversation UI, executable notebook, preflight, presentation and rehearsal | [Demo and release](WORKSTREAM_4_DEMO_RELEASE.md) |

## Shared branch rule

Each person starts from the same agreed baseline and changes only the files in
their tutorial. One issue maps to one branch and one pull request. Teo pulls
and merges the branches in dependency order. A screenshot is supporting
evidence, never the only evidence: each PR includes the exact commands run and
their result.

Before opening any PR:

```bash
conda activate environment
python scripts/validate_fixture.py
python scripts/validate_artifacts.py
python -m pytest -q
```
