# FoodGraph Evidence Workbench Design System

## 1. Atmosphere & Identity

FoodGraph feels like a precision scientific instrument for inspecting
food-label evidence: calm, legible and candid about uncertainty. Its focal
surface is the **Query Dock**, a compact obsidian command surface that makes the
natural-language question feel like the start of a controlled experiment. The
signature is the **Evidence Signal**, a saffron line that continues from that
question through the Proof Spine, selected graph edges, result selection and
evidence numbering. This line always encodes provenance; it is never ambient
decoration.

The original single-workbench visual contract is
`docs/design/foodgraph-workbench-concept-v2.png` at its native 1586 × 992
desktop viewport. It defines the dark Query Dock, compact proof pipeline,
open graph canvas, persistent structured-answer ledger and developer-grade
Cypher inspector. The original exploration remains at
`docs/design/foodgraph-workbench-concept.png` for comparison only. The v2
reference remains the Graph Explorer geometry reference. The application shell
now distributes those capabilities across focused pages instead of forcing all
regions onto every screen.

## 2. Color

### Palette

| Role | Token | Value | Usage |
|---|---|---:|---|
| Canvas | `--canvas` | `#F3F5F2` | App background |
| Surface | `--surface` | `#FFFFFF` | Working surfaces |
| Surface muted | `--surface-muted` | `#F0F3EE` | Code gutter, quiet rows |
| Ink | `--ink` | `#151815` | Primary text |
| Ink secondary | `--ink-secondary` | `#616861` | Metadata and hints |
| Ink tertiary | `--ink-tertiary` | `#909790` | Disabled text |
| Rule | `--rule` | `#DCE1DA` | Structural borders |
| Rule strong | `--rule-strong` | `#C3CAC1` | Selected boundaries |
| Obsidian | `--obsidian` | `#101719` | Query Dock and technical focus |
| Obsidian raised | `--obsidian-raised` | `#172023` | Inputs and selected dark controls |
| Obsidian ink | `--obsidian-ink` | `#F7F8F5` | Text on the Query Dock |
| Saffron | `--saffron` | `#FFB000` | Primary action and Evidence Signal |
| Saffron strong | `--saffron-strong` | `#E79A00` | Hover and selected boundaries |
| Saffron soft | `--saffron-soft` | `#FFF4C7` | Selected evidence |
| Saffron ink | `--saffron-ink` | `#614500` | Text on saffron-soft |
| Verified | `--verified` | `#168557` | Passed gates and live health |
| Verified soft | `--verified-soft` | `#E7F4ED` | Passed-state surface |
| Rejected | `--rejected` | `#B84435` | Rejection and unavailable states |
| Rejected soft | `--rejected-soft` | `#FBE9E5` | Error-state surface |
| Product | `--node-product` | `#CB8A00` | Product nodes only |
| Ingredient | `--node-ingredient` | `#238650` | Ingredient nodes only |
| Allergen | `--node-allergen` | `#C94C43` | Allergen nodes only |
| Brand | `--node-brand` | `#7355A7` | Brand nodes only |
| Source | `--node-source` | `#986B2B` | Source nodes only |

Accent color is saffron. Taxonomy colors are restricted to graph nodes and
their matching evidence labels. Status is always communicated by icon and text,
never by color alone.

## 3. Typography

| Level | Size | Weight | Line height | Usage |
|---|---:|---:|---:|---|
| Display | `clamp(2rem, 4vw, 3.5rem)` | 650 | 1.05 | Empty/withheld state title |
| H1 | `1.5rem` | 650 | 1.2 | Screen title |
| H2 | `1.125rem` | 650 | 1.3 | Workspace regions |
| H3 | `0.9375rem` | 650 | 1.4 | Evidence/result titles |
| Body | `0.9375rem` | 450 | 1.55 | Default UI copy |
| Body small | `0.8125rem` | 450 | 1.5 | Metadata |
| Caption | `0.6875rem` | 650 | 1.35 | Uppercase structural labels |
| Code | `0.8125rem` | 450 | 1.65 | Cypher, IDs and parameters |

- Primary: Manrope Variable, system sans fallback.
- Mono: IBM Plex Mono, ui-monospace fallback.
- No third type family. IDs and measured values use tabular numerals.

## 4. Spacing & Layout

All spacing derives from a 4px base: `4, 8, 12, 16, 20, 24, 32, 40, 48, 64`.

- Desktop application shell: 49px global header, 232px navigation sidebar and a
  flexible content viewport. Content remains centered at a 1586px maximum
  working width; wider displays add quiet outer margins.
- Conversations fills the desktop viewport below the global header and page
  gutters; only its thread and history regions scroll. Short viewports fall
  back to page scrolling rather than clipping the composer.
- Reference desktop grid at 1586px: 229px Proof Pipeline, 14px gutter,
  flexible 875px workspace, 14px gutter and 425px Structured Answer.
- Composer: 211px left inset, 19px right inset, 114px height at the reference
  viewport. It overlaps the pipeline alignment by 47px and spans the working
  and answer columns.
- Workbench: one fixed-height desktop instrument (`728px` proof pipeline,
  `769px` workspace/ledger). Short browser windows scroll the page instead of
  compressing and overlapping the pipeline. The center keeps the graph and
  Cypher inspector visible together; product lists do not push the code
  inspector below the fold.
- Graph/code split at the reference viewport: approximately 448px / 280px.
- Structured Answer owns a fixed header and footer; only its evidence list
  scrolls.
- Mobile below 760px: one column; top status condenses, Proof Spine becomes
  horizontal and scrollable, ledger follows the graph, code scrolls horizontally.
- Tablet 760–1100px: spine collapses to icons and ledger becomes a lower region.

### Page hierarchy

- `Ask FoodGraph` is the default, answer-first page.
- `Recipe Studio` composes a small evidence-backed meal plan from products in
  the active snapshot. It keeps product selection, quantities, declared
  allergens, calculation coverage and the ordered preparation path visible at
  the same time.
- `Conversations` is an answer-first multimodal workspace. Text uses the saved
  chat, while call mode starts once, detects turns automatically, supports
  interruption and persists across page navigation. Speech is interpreted
  transiently but its words are never rendered in or saved to the chat.
  Evidence is contextual and opens as a sidecar instead of competing with an
  empty chat.
- `Graph Explorer` preserves the graph/code/ledger instrument layout.
- `Query Lab` owns natural-language and direct-Cypher query inspection.
- `Evidence & Audit` owns Proof Pipeline and complete provenance traces.
- `Evaluation`, `Data & Sources` and `System` expose operational context without
  crowding the primary task.

## 5. Components

### Action Button
- **Variants:** primary saffron, quiet, icon-only.
- **States:** default, hover, active, keyboard focus, disabled, loading.
- **Accessibility:** native button; 44px minimum target; text label or `aria-label`.
- **Motion:** transform and opacity only, 120ms ease-out.

### Query Dock
- **Structure:** title, labelled textarea or audit fields, primary action, mode
  switch, plain-language contract, replay selector and keyboard hint.
- **States:** idle, focused, loading, unsupported question, service unavailable.
- **Accessibility:** persistent label, error adjacent to textarea, Enter shortcut
  never blocks multiline input.
- **Visual:** obsidian surface; saffron is reserved for the active mode, focus
  ring, Evidence Signal and primary action.

### Application Sidebar
- **Structure:** grouped Workspace, Trust and Data navigation with one active
  destination, a Workspace History action, collapse control and mobile drawer.
- **States:** expanded, compact, mobile-open, active, hover, focus and disabled
  while a non-cancellable evidence operation is committing its result.
- **Accessibility:** semantic navigation, current page through
  `aria-current="page"`, labelled collapse/menu controls and Escape-close on
  mobile.
- **Visual:** white scientific surface, one-pixel rule, compact Lucide icons;
  active navigation uses saffron-soft and ink rather than a filled brand block.
- **Compact geometry:** collapse, navigation and account controls all use the
  same centered 44px square target.

### Trust Strip
- **Structure:** compact Grounded, Query validated, Evidence attached and
  Answer ready states.
- **Purpose:** replaces the permanent Proof Pipeline on task-focused pages.
- **Interaction:** links to Evidence & Audit when a full trace is required.
- **Accessibility:** every state includes text and an icon; it never relies on
  color alone.

### Conversation Composer
- **Structure:** one multiline text field, Start voice conversation and Send.
  The Send control stays vertically centered as the field grows. Conversations
  never renders the global Query Dock, a second voice input or redundant
  scope/keyboard metadata.
- **States:** text idle, voice connecting, listening, checking evidence,
  speaking, muted, interrupted, provider unavailable and error.
- **Voice contract:** microphone permission follows an explicit start action;
  server-side VAD commits turns automatically; the call persists across
  FoodGraph pages; speech remains interruptible; End conversation releases the
  microphone, transient transcript context and playback resources.
- **Accessibility:** 44px controls, a dedicated polite status live region,
  state captions without spoken-word transcription; waveform motion is
  decorative and disabled under reduced motion.
- **Privacy:** the start state discloses that live transcription uses the
  configured voice provider. Raw audio is not retained by FoodGraph. Call-mode
  words are neither displayed nor written to saved chats or activity history;
  bounded process-local context is deleted when the call ends.

### Conversation History
- **Structure:** a quiet left rail with New chat, saved thread titles, last-used
  dates and a secondary delete action. Opening a thread restores its bounded
  context; New chat never deletes the previous thread.
- **Desktop shell:** when the application navigation is compact, Conversations
  expands to the 1500px working-width cap instead of retaining the narrower
  reading width.
- **Responsive:** desktop keeps the rail beside the active thread; tablet and
  mobile place it above the thread as a horizontally scrollable recent-chat
  strip.
- **Accessibility:** native navigation and buttons, `aria-current` on the open
  thread, explicit delete labels and visible focus.

### Workspace History
- **Entry point:** History is a first-class action in the Workspace group of
  the application sidebar. It uses the same 48px navigation geometry and
  saffron-soft expanded state as the surrounding destinations; it is not
  duplicated in the global header.
- **Structure:** a centered, symmetric modal up to 960px wide with a balanced
  header, full-width search, surface filters and a two-column chronological
  list of every persisted interaction across Ask FoodGraph, Graph Explorer,
  Query Lab, Conversations, Audit, Recipe Studio and voice.
- **Interaction:** opening an item returns to its originating workspace and
  restores the prompt or bounded saved conversation; older entries paginate
  without pruning the persisted local history. Search and surface filters run
  across the complete server-side history, not only the loaded page. Bootstrap
  previews are excluded, while explicit failed attempts remain visible.
- **Responsive:** desktop and tablet use the centered dialog over a quiet
  scrim; mobile uses a full-screen dialog with a single-column history list.
- **Accessibility:** a native modal dialog contains focus, restores focus on
  close, supports Escape and backdrop dismissal, labelled filter state, polite
  loading updates and 44px minimum targets.

### Conversation Header
- **Structure:** title and grounded runtime status only. Model selection,
  internal turn limits and duplicate New actions are not exposed here; the
  history panel owns the single New chat control.
- **Accessibility:** the grounded status includes text and an icon; New chat
  remains a labelled 44px native button in Conversation History.

### Conversation Thinking Trail
- **Structure:** one reassuring status sentence plus the three real stages:
  understand the question, search the reviewed graph and verify sources.
- **Motion:** a small saffron pulse advances through the trail using only
  opacity and transform. Reduced-motion users receive the same text without
  looping movement.
- **Copy:** describes user-visible progress and never exposes tool names,
  queries, model reasoning or internal identifiers.

### Conversation Product Modal
- **Structure:** a centered, dismissible product modal opened from the latest
  certified assistant message. The product is the visual lead: package image,
  full name, brand, Nutri-Score and declared allergens; claim, source and
  certificate details remain secondary and scannable.
- **Integrity:** product identity, audited claim and source are hydrated from
  the same answer certificate. Product code, allergen, fact ID, source URL and
  capture time must all match for current certificates. Legacy saved answers
  may be restored only when product code, allergen and certified fact ID match
  the active reviewed snapshot; otherwise the product action stays unavailable.
- **Clarity:** the transcript uses human product names and plain-language
  claims; stable product and fact IDs remain labelled inside the modal.
  Saffron outlines only the currently selected fact.
- **Placement:** centered over a quiet scrim without changing transcript
  geometry; it uses a two-column evidence layout on desktop and one scrollable
  column on mobile.
- **Purpose:** Conversations shows `Verified`, source count, Play answer and
  View product inline. Evidence & Audit remains the home of the full proof
  pipeline.

### Proof Pipeline
- **Structure:** ordered numbered steps for Ground, Query, Audit and Agent,
  each with a separate icon, title, detail and explicit status. A compact
  validated schema plan anchors the lower region.
- **States:** waiting, running, passed, rejected, fallback, withheld.
- **Accessibility:** semantic ordered list; status text is never color-only.
- **Motion:** current step may enter with 160ms opacity/translate; disabled under
  reduced motion.
- **Placement:** complete pipeline appears only in Evidence & Audit. Other pages
  use Trust Strip.

### Graph Canvas
- **Structure:** accessible SVG, labelled nodes and relationships, compact
  zoom/search/focus toolbar and an in-canvas legend.
- **States:** loading skeleton, empty, selected node, keyboard focus, error.
- **Accessibility:** every node is a real button outside the SVG reading order;
  the SVG is a visual mirror with an accessible summary.

### Manual Graph Explorer
- **Purpose:** a separate inspection instrument, not another answer screen. It
  searches the captured snapshot by product, brand, ingredient or allergen,
  then loads the selected product's bounded one-hop Neo4j neighborhood.
- **Structure:** entity-type tabs, bounded snapshot search, result rail, graph
  canvas, node-type visibility filters and a selected-node inspector.
- **Interaction:** selecting a product loads only its server-returned
  neighborhood; selecting a node changes the inspector without moving nodes.
  Relationship names live in the footer rather than overlaying graph edges.
- **Accessibility:** result rows, filters and graph nodes are native buttons;
  filtering uses `aria-pressed`; no graph information exists only on hover.

### Evidence Ledger
- **Display label:** Structured Answer.
- **Structure:** six compact ordered evidence rows where available: product,
  selected fact, declared allergen, brand, source and nutrition/secondary
  evidence. Stable IDs, URLs, capture time, confidence and fallback status
  remain visible.
- **States:** empty, selected, loading, unavailable, withheld.
- **Accessibility:** external sources announce new tab; IDs are copyable text.

### Code Inspector
- **Structure:** Generated Cypher / Audit trail tabs, validation status,
  copy/download controls, code, parameters/profile/safety metadata and a
  persistent execution footer.
- **States:** candidate, rejected, reviewed fallback, explained, executed, error.
- **Accessibility:** tabs follow ARIA tab semantics; code is selectable and
  horizontally scrollable; rejected candidates are never hidden in a toast.

### Result Row
- **Structure:** product name, stable code, brand, Nutri-Score, allergens and
  source count.
- **States:** default, hover, selected, keyboard focus, empty.
- **Accessibility:** one clear select action and labelled image when available.

### Recipe Brief
- **Structure:** a plain-language cooking brief, one recipe-style selector,
  servings, declared-allergen exclusions and one Generate action. The local
  model may choose only products explicitly supplied from the reviewed
  snapshot; calculations and provenance remain deterministic.
- **Layout:** the heading owns a full row, controls align to a shared 12-column
  grid and the output surface uses the remaining viewport height. The form
  keeps generous gaps and never compresses into an uneven cluster.
- **Styles:** balanced, high protein, high fibre, lower sugar, plant based,
  vegetarian and quick are generation goals, never medical or suitability
  claims.
- **States:** ready, generating, reviewed offline fallback, conflict,
  incomplete nutrition coverage and generated.
- **Accessibility:** native textarea/select/checkbox/number controls with
  persistent labels. Exclusions are declaration filters and never safety
  claims.

### Recipe Workspace Navigation
- **Structure:** a dedicated vertical sub-sidebar containing Create recipe,
  My recipes and Source library. Each mini chapter has one task label and one
  concise count or description; the active section uses saffron-soft. Snapshot
  status stays in the sub-sidebar footer so it does not compete with the active
  workspace.
- **Responsive:** the sub-sidebar sits beside the recipe canvas on wide
  desktops. Below 1100px it becomes a compact three-choice workspace bar; on
  mobile it remains a horizontally scrollable switcher.
- **Purpose:** creation, private drafts and external reference browsing never
  compete in the same modal.

### Saved Recipe Detail
- **Structure:** a selectable private-draft list beside one readable detail
  surface with title, summary, servings, time, ingredients and ordered steps.
- **States:** loading, empty, unavailable, selected and published.
- **Accessibility:** native navigation buttons with `aria-current`; dates use
  semantic `time` elements and the mobile list scrolls horizontally.

### Recipe Source Library
- **Structure:** server-bounded search over the revision-pinned Wikibooks
  catalog. Equal-height cards use a 16:9 source-declared photo when available,
  a deliberate fallback otherwise, a short summary, essential facts and a
  separate original-source action.
- **Interaction:** opening a card launches a native detail dialog with the
  full ingredient list, ordered preparation, servings/time, FoodGraph link
  coverage and source/image attribution. Save stores the pinned external
  reference in My recipes; it does not turn that reference into a certified
  FoodGraph composition.
- **Images:** cached images retain author, license and source URL in the
  committed manifest. The application never requires network image fetches.
- **Boundary:** source recipes are inspiration references and open at their
  attributed source. They are never presented as FoodGraph-generated or
  nutrition-calculable recipes.

### External Recipe Detail
- **Structure:** image and attribution lead, followed by concise recipe facts,
  ingredients, ordered preparation and a quieter evidence boundary.
- **Accessibility:** a native modal dialog contains focus, supports Escape,
  restores focus on close and exposes labelled 44px close, source and save
  actions. Missing photos and missing source procedure are explicit states.

### Recipe Roadmap
- **Structure:** one ordered preparation path, ingredient quantities and the
  selected product attached to every ingredient slot.
- **Visual:** the Evidence Signal connects steps in order; product imagery is
  used only where the source snapshot supplies it.
- **Interaction:** product alternatives update the calculation and graph
  together; no option is silently replaced.

### Nutrition Ledger
- **Structure:** total and per-serving energy, macronutrients, fibre and salt,
  followed by calculation coverage and source inputs.
- **Contract:** values are derived as
  `quantity_g / 100 × product_value_100g`; missing inputs remain unknown instead
  of becoming zero.
- **Placement:** paired with the Recipe Roadmap on desktop and follows it on
  tablet/mobile.

## 6. Motion & Interaction

- Micro feedback: 100–150ms ease-out.
- Panel/state transition: 180–200ms ease-out.
- Only `transform` and `opacity` animate.
- The Proof Spine advances once per resolved stage; there are no ambient loops.
- `prefers-reduced-motion: reduce` disables non-essential transitions.
- Hover never carries information that cannot be reached by focus or touch.

## 7. Depth & Surface

Strategy: **tonal shifts with restrained elevation**.

- Working regions use one-pixel rules and near-white tonal shifts.
- The Query Dock uses a layered neutral shadow and a quiet top-edge highlight;
  graph nodes use only a one-pixel ring plus a two-pixel lift on interaction.
- Radius scale is 7px for controls, 12px for major regions, and 999px only for
  circular graph/status markers.
- No glass, glow, nested card stacks, decorative blur or marketing gradients.
