# FoodGraph presentation audit and preservation map

## Audited source

`presentation/foodgraph-live-presentation.html` before the Inside the Evidence
redesign. The exact original is preserved in
`presentation/foodgraph-live-presentation.backup.html`.

## Findings

- The source already contained ten chapters, keyboard navigation, previous/next
  controls, swipe navigation, fullscreen, presenter notes, responsive rules and
  reduced-motion CSS.
- It was a traditional show/hide slide deck with no persistent graph world,
  state machine, URL state, evidence inspector or rendering fallback.
- Google Fonts were loaded at runtime and several chapters depended on
  uncommitted screenshots under `output/`; both violated fresh-clone offline
  reliability.
- Hidden controls remained focusable, chapter changes were not announced, and
  the current chapter was not represented in the URL.
- The deck did not consume the validated fixture and did not identify Open Food
  Facts as crowdsourced data.

## Compatibility map

| Existing feature | Preserved implementation | Improved implementation |
|---|---|---|
| Ten chapters | Same narrative substance and order | Continuous document plus persistent world |
| Arrow / Space navigation | Central navigation controller | Stable state transitions and URL hash |
| Home / End | Central navigation controller | Deterministic first/last chapter recovery |
| Fullscreen | Browser Fullscreen API | Error-safe toggle and labelled control |
| Presenter notes | Notes from chapter definitions | Current/next cues, mode and fallback state |
| Swipe navigation | Pointer/touch gesture | Ignores interactive controls |
| Responsive layout | CSS breakpoints | Semantic mobile reading order and fallback |
| Reduced motion | Media query | Media query plus explicit runtime toggle |
| Visible controls | Previous/next/fullscreen/notes | Chapter rail, inspector and mode controls |

## Grounding corrections

- Uses snapshot `off-20260721-e383affaf5f5`, captured
  `2026-07-21T14:40:46Z`.
- Uses the real structured field `allergens_tags[]`; it does not invent
  `ingredients_text`.
- Describes Open Food Facts as a crowdsourced source and avoids medical or
  allergy-safety claims.
- Guaranteed Demo Mode does not require Neo4j, a model API or network access.
