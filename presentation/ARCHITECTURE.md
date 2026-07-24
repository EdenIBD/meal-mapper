# Inside the Evidence architecture

## Runtime shape

The presentation is a vanilla Vite application. It keeps the existing
deterministic presentation contracts and adds an immersive visual layer.

```text
validated JSON snapshot
        │
        ├── semantic HTML chapters and inspector
        ├── one cinematic scene-plate controller
        │     ├── ten locally committed photoreal room plates
        │     ├── continuous crossfade + restrained 2.5D pan
        │     └── exact reduced-motion chapter stops
        ├── one deterministic Cytoscape graph
        └── chapter-specific warm room image + semantic text fallback
```

- `PresentationController` owns chapter, panel, view, motion, mode, scenario
  and scroll-to-scene coordination.
- `ScenePlateController` owns plate blending, subtle depth motion and exact
  chapter progress.
- `public/scenes/` contains the final generated kitchen environments.
- `Graph2DController` uses the same snapshot graph and evidence path.
- `foodgraph-demo-snapshot.json` remains the browser source of truth.

## Scroll and scene travel

Each semantic chapter remains a normal document section with a stable ID and
URL hash. The sections are longer than one viewport so the visual journey has
distance.

A passive scroll listener is coalesced through one animation frame:

1. measure the chapter top anchors;
2. locate the current pair of anchors;
3. convert local scroll progress to a global value from `0` to `1`;
4. blend the current and next room plate;
5. apply a small opposing pan and scale for parallax-like depth;
6. update the copy threshold.

The `IntersectionObserver` still owns active chapter copy, title, rail,
presenter notes and fallback state. Reduced motion bypasses interpolation and
applies the exact chapter stop.

## Ten-space world

The scene contains spatially separated groups for the atrium, claim shell,
evidence chamber, pantry, query passage, tool room, recipe studio, local
archive, listening alcove and proof table.

Only the current and adjacent room are visible during travel. Continuity comes
from shared plaster, stone, oak and steel materials plus one saffron evidence
thread; the background, camera angle, scale and dominant object change every
chapter.

The scene has no perpetual render loop, downloaded models or CDN requests.

## Public rendering contract

`ScenePlateController` preserves:

- `constructor(root)`;
- `applyChapter(index, immediate)`;
- `setJourneyProgress(progress, immediate)`;
- `highlightScenario(id)`;
- `setReducedMotion(bool)`;
- `resetCurrent()`;
- `dispose()`.

Images use `object-fit: cover`, local lazy loading after the first two scenes
and CSS compositor transforms. Inline scene state is cleared on disposal.

## Evidence and safety

All facts, answers, query text and boundaries remain HTML. WebGL illustrates
the route but is never the only carrier of meaning.

The default mode reads the committed validated snapshot and needs no Neo4j,
network, microphone or model API. Local Live remains optional and is accepted
only when `/api/meta` matches:

- database `foodgraph`;
- active snapshot ID;
- complete fixture SHA-256.

The browser never receives credentials and never exposes a raw-Cypher
execution endpoint.

## Fallback ladder

1. cinematic ten-scene journey;
2. deterministic Cytoscape evidence graph;
3. ten chapter-specific room captures, with the legacy evidence SVGs retained
   only for noscript and compatibility coverage;
4. semantic HTML and `noscript` evidence path.

The Query, Trace, Evidence and voice-safe text surfaces work independently of
the renderer.

## Voice and Text2Cypher

Voice replays a deterministic reviewed interaction. Text accepts only the
three normalized reviewed questions; unsupported input stops before query
generation.

Generated Cypher stays visible and is represented as passing:

- single-statement validation;
- read-only validation;
- schema allowlisting;
- parameter validation;
- literal result bound and timeout metadata.

The presentation never equates generated text with controlled execution.

## Accessibility and performance

- semantic headings and ordered evidence paths;
- native controls and visible focus;
- ARIA tabs, live announcements and focus return;
- keyboard, touch and scroll navigation;
- explicit motion toggle plus `prefers-reduced-motion`;
- locally bundled fonts and dependencies;
- update-on-scroll, resize, interaction or short tween only;
- no force simulation, continuous shader or particle animation.
