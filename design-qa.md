# FoodGraph Workbench — final design QA

## Reference and state

- Reference: `docs/design/foodgraph-workbench-concept-v2.png`
- Comparison viewport: `1586×992`, identical to the reference image
- Verified state: Ground scene, real Neo4j result, six evidence-backed structured-answer rows

## Geometry check

- Header: 49px
- Query dock: x=212, y=61, width=1358, height=114
- Proof pipeline: x=16, y=189, width=229
- Center workspace: x=259, y=189, width=872
- Structured answer: x=1145, y=189, width=425
- Graph and Cypher inspector remain visible together; there is no page-level overflow at the reference viewport.

## Interaction check

- Ground, Query, Audit and Agent scene switching works.
- The primary action label and contract update with the selected scene.
- Graph zoom, reset, relationship-label toggle and fullscreen affordances are wired.
- Generated Cypher and Audit trail tabs are keyboard-semantic tabs.
- Copy and download actions are wired; the evidence ledger exports JSON.
- Ground executes against the local API and returns a real neighborhood plus six backed evidence rows.

## Responsive and accessibility check

- At `768×1024` and `375×812`, the document has no horizontal overflow.
- The pipeline becomes a four-step horizontal control and the graph becomes scrollable entity cards.
- Tablet cards use a dense two-column grid; mobile cards use one full-width column.
- Regions, tabs, pressed states, status output and control labels are exposed through semantic HTML/ARIA.
- Green is reserved for passed gates; unexecuted Query, Audit and Agent stages remain visibly waiting.

## Deliberate differences from the concept

- Product names, IDs, Neo4j version and evidence values come from the live fixture rather than illustrative mock data.
- The concept shows every pipeline stage as passed; the implementation reports only stages actually executed in the current scene.
- Ground shows a reviewed, read-only evidence traversal instead of claiming that an LLM-generated Cypher query ran when it did not.

## Automated checks

- `npm run typecheck`: passed
- `npm run build`: passed
- `npm run check:react`: passed with non-blocking maintainability warnings
- `git diff --check -- DESIGN.md design-qa.md DESIGN_REVIEW.md docs/12_FRONTEND_WORKBENCH.md frontend/src`: passed
- Full Python suite: 113 passed

## Graph and structured-answer refinement

- Relationship paths terminate at node circumferences and are routed around node copy, so labels no longer visually cut the lines.
- `IN CATEGORY` uses a distinct blue relation path and lands on the Category node.
- Hover, selected and active states preserve the same node anchor on desktop and responsive layouts.
- Product rows display the Open Food Facts package image when available and retain an icon fallback.
- All links expose a pointer cursor.
- The structured-answer ledger uses one full-width column at `375×812`; the previous inherited three-column grid regression is removed.
