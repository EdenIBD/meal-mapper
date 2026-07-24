# FoodGraph — Inside the Evidence

## Launch

From Finder, double-click:

```text
presentation/run-demo.command
```

Or from a terminal:

```bash
./presentation/run-demo.sh
```

The launcher serves the prebuilt presentation at:

```text
http://127.0.0.1:4174/foodgraph-live-presentation.html
```

The presentation intentionally uses localhost instead of `file://`.

## Build and validate

```bash
npm --prefix presentation install
npm --prefix presentation run build
npm --prefix presentation run check
```

Alternative server if the launcher is unavailable:

```bash
python3 -m http.server 4174 --bind 127.0.0.1 --directory presentation
```

Then open `http://127.0.0.1:4174/dist/index.html`.

## Presentation controls

| Key | Action |
|---|---|
| `ArrowRight`, `Space`, `PageDown` | Next chapter |
| `ArrowLeft`, `PageUp` | Previous chapter |
| `Home`, `End` | Opening, closing |
| `Alt` + `1`…`0` | Jump directly to chapter |
| `F` | Fullscreen |
| `R` | Reset the current scene |
| `E`, `Q`, `T` | Evidence, generated query, trace |
| `D` | Attempt Local Live Mode / return to snapshot |
| `M` | Toggle reduced motion |
| `V` | Replay the deterministic recorded voice interaction |
| `2`, `3` | Force 2D fallback / return to cinematic scene |
| `N` | Presenter notes |
| `Escape` | Close an open panel |

The prompt assigns both chapter jumps and rendering modes to `2` and `3`.
Emergency rendering recovery wins: plain `2`/`3` changes the view; direct
chapter jumps use `Alt` plus the digit or the chapter rail.

## Guaranteed Demo Mode

This is the default and recommended live path.

- Snapshot: `off-20260721-e383affaf5f5`
- Captured: `2026-07-21T14:40:46Z`
- Source: Open Food Facts, a crowdsourced food-product database
- Database name when Neo4j is used elsewhere: `foodgraph`
- Network, Neo4j, microphone and model APIs are not required

The three deterministic questions cover direct structured evidence, source
provenance and capture time.

## Local Live Mode

Press `D`. The presentation probes the repository's controlled same-origin
`/api/meta` endpoint and accepts it only when the database is `foodgraph` and
its active fixture matches the presentation snapshot. The default static
launcher does not proxy the API, so Local Live Mode requires serving the
presentation through the FoodGraph web origin or an equivalent controlled
same-origin proxy. It never exposes credentials and never sends arbitrary
Cypher from the browser. If the backend is absent or mismatched, a calm notice
appears and the presentation returns to the validated snapshot.

## Fallbacks

- Press `2` for the complete Cytoscape 2D graph.
- Add `?view=static` for the chapter-specific warm room presentation.
- Disable JavaScript to verify the semantic text-only path.
- WebGL context loss automatically preserves the chapter and moves to 2D.

## Preserved features

- Ten original narrative topics.
- Arrow, Space, Home and End navigation.
- Fullscreen, presenter notes and swipe navigation.
- Responsive behavior and reduced motion.
- Current FoodGraph copy and evidence-first safety boundaries.

## New features

- One persistent Three.js Evidence Constellation.
- Deterministic GSAP camera and chapter transitions.
- Scroll plus keyboard storytelling.
- Actual committed snapshot and three deterministic scenarios.
- Evidence, generated Cypher and trace inspector.
- Recorded voice interaction plus an equivalent text-input fallback.
- Cytoscape 2D, ten chapter-specific room images and semantic text fallbacks.
- URL chapter state, chapter announcements and focus management.
- Explicit snapshot/live and motion indicators.
- WebGL context-loss recovery.

## Safety and interpretation

Open Food Facts is crowdsourced and may be incomplete or inaccurate. FoodGraph
shows what the captured source data declares; it does not provide medical
advice, an allergy-safety guarantee, nutritional diagnosis or absolute product
truth.

The Text2Cypher chapter demonstrates the architecture and a reviewed read-only
query. The static presentation does not execute arbitrary Cypher and contains
no Neo4j credentials, API keys or model tokens.

## Accessibility notes

- Essential content is semantic HTML, never canvas-only.
- Node types differ by shape, label and position as well as color.
- Keyboard focus is visible and controls use native elements.
- Inspector tabs follow ARIA tab behavior.
- Reduced motion can be selected in the UI or inherited from the OS.
- Static and textual evidence paths remain available without WebGL.

## Performance notes

- Pixel ratio is capped at 1.5.
- Three.js renders on demand rather than in a permanent loop.
- Geometries and materials are reused.
- Cytoscape uses preset positions and no live force simulation.
- Fonts and libraries are included in the build.

## Known limitations

- Local Live Mode needs a separately controlled, same-origin backend; the
  guaranteed competition path remains the snapshot.
- No live microphone or audio is required or bundled. Voice is demonstrated
  through a deterministic recorded interaction, keyboard replay and equivalent
  text-input path.
- The static room fallback cannot reproduce camera motion, but preserves the full
  evidence story.
- Open Food Facts product image URLs are intentionally not used because the
  guaranteed presentation must remain offline.

## Rehearsal checklist

1. Run the launcher with Wi-Fi disabled.
2. Confirm `VALIDATED SNAPSHOT`.
3. Step through all ten chapters with Space.
4. Open Evidence, Query and Trace with `E`, `Q`, `T`.
5. Press `2`, verify the 2D path, then press `3`.
6. Toggle reduced motion with `M`.
7. Replay the recorded voice path with `V` and submit its text fallback.
8. Toggle fullscreen and presenter notes.
9. Confirm the snapshot ID and capture time.
10. Keep `dist/index.html?view=static` open in another tab.
11. Disable operating-system notifications and connect the charger.

## Emergency checklist

- Scene looks wrong: press `R`.
- GPU/WebGL problem: press `2`.
- Animation problem: press `M`.
- Return to start/end: `Home` / `End`.
- Close overlays: `Escape`.
- Neo4j unavailable: stay in Guaranteed Demo Mode.
- Interactive rendering unavailable: open `dist/index.html?view=static`.
