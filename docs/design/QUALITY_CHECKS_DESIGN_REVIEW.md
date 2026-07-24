# Design Review: Quality Checks

Reviewed against `DESIGN.md`, the versioned evaluation contract and the live
Workbench on 24 July 2026.

## Evaluator v3 follow-up

The original findings below describe the historical evaluator-v1 screen.
Evaluator v3 was rerun on 24 July 2026 and now records 32/32: retrieval is 5/5,
R01 and R05 pass, and the Workbench no longer renders the historical-baseline
warning or failed-case cards. The scoped metric labels, public diagnostics and
reproducibility controls remain in place.

## Screenshots

- `screenshots/quality-checks-review/review-quality-desktop-1280.png`
- `screenshots/quality-checks-review/review-quality-tablet-768.png`
- `screenshots/quality-checks-review/review-quality-mobile-375.png`

## Conclusion

The page is useful and honest enough for the current demo: it renders the
committed 32-case benchmark, refuses reports for a different fixture and keeps
the two failed retrieval cases visible. It is not yet a complete diagnostic
surface because several labels overstate what the metrics measure and failed
cards omit the condition that actually failed.

## Implementation status

Implemented on 24 July 2026. The public contract now includes safe failure
reason codes, anchor presence and candidate counts; the UI uses scoped metric
names, exposes live-versus-replay execution, distinguishes loading from
unavailable, supports a public JSON download and provides the reproducible
local command. Progress indicators now expose native progressbar semantics.

The historical v1 report was not rerun with a different model. R01/R05 anchor
presence was backfilled from the preserved pass condition, candidate counts
and verified active-graph category membership. Future evaluator v2 runs record
the benchmark and evaluator hashes directly.

## Must fix

1. Rename `Search relevance` to `Vector category precision`. The displayed
   92% is the mean share of vector candidates satisfying a reviewed category
   constraint, not general relevance or expected-product recall.
2. Rename and scope `Graph filter accuracy` and `Evidence coverage` to the five
   retrieval cases. They are not global product or application quality scores.
3. Expose a public failure reason plus `anchor_in_vector` and
   `anchor_in_graph`. R01 currently shows 100% for all visible metrics while
   remaining failed because the reviewed anchor is missing from at least one
   candidate set.
4. Replace “product, safety and evidence checks” with the measured domains:
   retrieval, query-safety, provenance and bounded agent control.
5. Give the progress indicator `role="progressbar"` and
   `aria-valuemin`, `aria-valuemax` and `aria-valuenow`.

## Should fix

1. Label 30/32 as an unweighted benchmark pass count, not an overall accuracy
   estimate.
2. Show the execution mode prominently. Structured queries and embeddings were
   evaluated live, while agent cases used committed replay traces.
3. Separate snapshot size from model metadata; the current `Snapshot tested`
   card mixes 130 products with the query and embedding model names.
4. Distinguish loading from unavailable/mismatched-report states.
5. Add `benchmark_sha256` and evaluator/code revision metadata so freshness is
   not inferred from the fixture hash alone.
6. Add a safe report download and a short “How to reproduce” link or command.

## Keep

- The failed cases remain visible instead of being hidden by the 93.8% score.
- The case counts make the small benchmark size inspectable.
- The fixture hash, benchmark version and evaluation time are visible.
- The hierarchy and responsive reflow are clean at 1280, 768 and 375 px.
- There is no horizontal overflow or browser console error at the reviewed
  breakpoints.

## Remove or rewrite

- Rewrite the current `How to read this` copy; it does not explain the
  benchmark weighting, retrieval pass condition or live-versus-replay split.
- Do not add a generic “Run all checks” button unless it can run the exact
  versioned benchmark and publish a new fixture-bound report. A download and
  reproducibility action is safer for the local demo.
