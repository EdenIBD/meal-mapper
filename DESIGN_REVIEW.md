# Design Review: FoodGraph Evidence Workbench

Reviewed against: `DESIGN.md`
Philosophy: precision scientific instrument
Date: 2026-07-23

## Screenshots captured

| Screenshot | Breakpoint | Description |
|---|---:|---|
| `screenshots/review-workbench-desktop-1586.png` | 1586×992 | Ground state at the exact reference viewport |
| `screenshots/review-workbench-agent-1586.png` | 1586×992 | Agent replay with the complete evidence path, proof spine and certificate |
| `screenshots/review-workbench-tablet-768.png` | 768×1024 | Horizontal proof pipeline and compact graph-card layout |
| `screenshots/review-workbench-mobile-375.png` | 375×812 | Single-column graph cards with no horizontal overflow |

All four captures were inspected in the in-app browser after the final responsive pass.

## Design score: 95 / 100 — A

| Category | Score | Evidence |
|---|---:|---|
| Coherence | 19/20 | One saffron accent, one icon family, two intentional radius levels and a single restrained elevation language |
| Color discipline | 14/16 | Semantic tokens govern the surface; a few state-border hex values remain local to their status component |
| Hierarchy & typography | 16/16 | Query Dock → proof path → evidence ledger gives the evaluator a stable reading order |
| Layout & spacing | 12/12 | 4px spacing scale and breakpoint-specific reorganization; no document overflow at 390px |
| States | 12/12 | Loading, empty, rejected/withheld, fallback and verified output states are visible and local |
| UX writing | 11/12 | Actions name the operation and safety boundary; dense evidence IDs remain intentionally technical |
| Motion & polish | 11/12 | Feedback is restrained and reduced-motion is supported; the graph canvas texture is intentionally static |

## Must fix

None found in the reviewed flows.

## Should fix

1. Revisit microcopy size before a projector presentation if the room is large. The dense ledger intentionally favors information density, so the team should rehearse at the actual display scale rather than assuming laptop readability transfers.

## What works well

- The dark Query Dock creates a distinctive instrument identity without turning the application into a marketing page.
- The saffron signal connects prompt, gate progression, selected graph edges and evidence ordering.
- Responsive behavior reorganizes the system: horizontal proof pipeline, entity cards and labeled query-result cards replace desktop-only layouts.
- Graph-edge SVG rules are isolated from node-icon SVGs, preventing icons from escaping their cards during responsive reflow.
- Every important status has text and an icon; green is not used as decoration.
- Ground, Query, Audit and Agent remain visibly different proof contracts while sharing one component vocabulary.
