# Decision log

## D-001 - Theme

- **Status:** accepted
- **Decision:** build FoodGraph using a curated Open Food Facts snapshot.
- **Reason:** strong vector-plus-traversal story, clear provenance fields, understandable live demo, and feasible parallel work for four people.

## D-002 - Demo surface

- **Status:** accepted
- **Decision:** use one Jupyter notebook; do not build a separate frontend.
- **Reason:** the assignment evaluates knowledge-graph decisions, not UI engineering, and the deadline is short.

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
