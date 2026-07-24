You are a senior creative developer, interaction designer, Three.js engineer, information-visualization specialist, and frontend architect.

Your task is to redesign and implement an existing HTML presentation for a project called **FoodGraph** as a polished, cinematic, interactive web experience inspired by the narrative structure and interaction quality of premium sites such as Igloo Inc.

Do not copy Igloo’s branding, assets, visual identity, decorative effects, layouts, or content. Use it only as inspiration for:

* one continuous visual world;
* scroll-driven and keyboard-driven storytelling;
* a persistent WebGL canvas;
* cinematic but controlled camera movement;
* seamless transitions between chapters;
* strong integration between editorial HTML content and 3D scenes;
* a feeling that the audience is travelling through the project rather than clicking through disconnected slides.

The final experience must feel original and specifically designed around **knowledge graphs, evidence, provenance, auditability, local-first operation, and safe AI interaction**.

The purpose is not to create a generic futuristic 3D website.

The purpose is to make the core FoodGraph idea understandable:

> AI can answer. FoodGraph can show where the answer came from, what field supports it, what source supplied it, and when that information was captured.

The central evidence model is:

> Product → Fact → Source → Time

The presentation should allow the audience to visually follow that path.

---

# 1. EXISTING PROJECT

The current presentation exists at:

```text
/Users/teo/Downloads/Knowledge Graphs Session 2/foodgraph-competition-reference/presentation/foodgraph-live-presentation.html
```

Start by inspecting the complete existing file.

Do not discard the existing implementation blindly.

Identify and preserve all working functionality, including:

* slide or chapter navigation;
* keyboard navigation;
* presenter notes;
* fullscreen support;
* current content;
* existing demo-related controls;
* useful CSS variables;
* useful JavaScript logic;
* any current responsive behavior;
* any current accessibility behavior.

Create a backup before making major changes.

Suggested backup:

```text
foodgraph-live-presentation.backup.html
```

The current presentation is approximately ten slides:

1. Opening: “AI can answer. Can it prove?”
2. Trust gap: why an answer without source and time is insufficient
3. Evidence model: Product → Fact → Source → Time
4. Grounded product discovery
5. Safe Text2Cypher: generated query, validated as read-only
6. Evidence agent: limited tools, trace, and evidence certificates
7. Recipe intelligence: Recipe → Ingredient → Product → Evidence
8. Local-first memory and user control
9. Voice-ready architecture
10. Closing:
    “FoodGraph does not ask users to trust an answer. It gives them the path to inspect it.”

Preserve the substance of these ten chapters, but transform the presentation from a traditional slide deck into a continuous, cinematic, interactive experience.

---

# 2. CORE PROJECT CONTEXT

FoodGraph is a knowledge-graph assistant for food information, created for a live course or competition demonstration.

The central concept is:

## Evidence-first food intelligence

FoodGraph should not merely provide an answer about a food product.

It should expose a verifiable evidence chain:

```text
Product → Fact → Source → Time
```

Example question:

```text
Does this product declare milk?
```

A valid answer should be inspectable through:

* the selected product;
* the concrete product field or fact;
* the exact source;
* the snapshot or capture time;
* the generated graph query;
* the reasoning or tool trace;
* the resulting evidence certificate.

An example evidence chain might be:

```text
Product:
Example Chocolate Bar

Fact:
ingredients_text contains “whole milk powder”

Field:
product.ingredients_text

Source:
Open Food Facts

Snapshot:
off_snapshot_2026_06_18

Captured at:
2026-06-18T09:42:11Z
```

Open Food Facts must be represented accurately as a crowdsourced data source.

The presentation must not imply that FoodGraph or Open Food Facts provides:

* medical advice;
* dietary advice;
* allergy guarantees;
* nutritional diagnosis;
* clinical recommendations;
* absolute certainty about product composition.

Use careful language such as:

```text
The product declares milk in the captured source data.
```

Avoid language such as:

```text
This product is definitely safe or unsafe for a medical condition.
```

---

# 3. PRIMARY CREATIVE DIRECTION

Transform the presentation into a continuous experience called:

# Inside the Evidence

The audience should feel as though it is moving inside the structure of an answer.

Instead of ten visually disconnected slides, create:

* one persistent Three.js world;
* ten narrative chapters;
* a fixed WebGL canvas;
* HTML editorial content layered above the canvas;
* a deterministic camera journey;
* graph structures that transform between chapters;
* a clear beginning, escalation, demonstration, and conclusion.

Each chapter should be a controlled state of the same world.

Do not create ten completely separate Three.js scenes unless technically necessary.

Prefer:

* one renderer;
* one main scene;
* one camera;
* reusable node and edge objects;
* chapter-specific groups;
* state-driven visibility;
* chapter-specific camera targets;
* deterministic transitions.

The world should revolve around a central object called:

# Evidence Core

The Evidence Core represents an answer whose internal evidence structure can be inspected.

At the beginning, it appears compact and partially opaque.

As the presentation progresses, it opens into distinct layers:

```text
Product
Fact
Source
Time
```

The audience should gradually understand that every trustworthy answer is composed of these inspectable layers.

The Evidence Core should not look like:

* a piece of food;
* a floating hamburger;
* fruit;
* a molecular food model;
* a decorative sci-fi reactor;
* a magical orb with no semantic meaning;
* a random galaxy;
* a cryptocurrency visualization;
* a generic cyberpunk interface.

It should look like an information structure.

Possible visual characteristics:

* restrained geometric nodes;
* translucent planes;
* precise anchor points;
* structured paths;
* labelled information layers;
* relationship lines;
* field identifiers;
* source identifiers;
* timestamps;
* validation states;
* read-only states;
* snapshot states;
* inspectable metadata cards.

The visual language should communicate:

* traceability;
* structure;
* precision;
* verification;
* provenance;
* controlled access;
* confidence without overclaiming.

---

# 4. ABSOLUTE PRIORITIES

Prioritize these values in this exact order:

1. Storytelling clarity
2. Readability
3. Demo stability
4. Offline reliability
5. Deterministic behavior
6. Accessibility
7. Performance
8. Information accuracy
9. Visual polish
10. Experimental effects

Never sacrifice the first eight priorities for visual spectacle.

Every animation must answer at least one of these questions:

* What relationship is being explained?
* What part of the evidence chain is being revealed?
* What operation is the system performing?
* What source supports the answer?
* Why is the answer auditable?
* Why is the interaction safe?
* Why can the demo run locally?
* How does information flow through FoodGraph?

If an animation does not communicate something meaningful, remove it.

---

# 5. NON-NEGOTIABLE TECHNICAL CONSTRAINTS

The demo must remain:

* readable;
* robust offline;
* fast;
* accessible;
* deterministic;
* safe for a live presentation;
* usable on an ordinary laptop;
* operable without network access;
* capable of falling back when WebGL or GPU rendering fails.

Additional constraints:

* Neo4j runs locally.
* The Neo4j database is named `foodgraph`.
* The primary live-demo path must use a validated data snapshot included in the repository.
* The network must not be required.
* Jupyter Notebook remains a reproducible demo surface.
* No credentials may be exposed in browser code.
* No API key may appear in the presentation source.
* No Neo4j password may appear in the presentation source.
* No unrestricted raw-Cypher endpoint may be exposed.
* Text2Cypher must show the generated query.
* Text2Cypher must only accept read-only Cypher.
* Open Food Facts must be described as crowdsourced.
* The browser should never connect directly to Neo4j with privileged credentials.
* The presentation must remain usable if Neo4j is not running.
* The presentation must remain usable if the network is unavailable.
* The presentation must remain usable if WebGL cannot initialize.
* The presentation must remain usable with reduced motion.
* Important information must not exist exclusively inside WebGL.
* All essential text must remain HTML or accessible DOM content.
* Do not use remote CDN dependencies in the final build.

---

# 6. TECHNICAL STACK

Use the following recommended stack unless inspection of the existing project reveals a strong reason to adjust it.

## Required

### Three.js

Use Three.js for:

* the persistent 3D scene;
* the Evidence Core;
* camera movement;
* graph-node positioning in 3D;
* evidence-path highlighting;
* controlled scene transformations;
* depth-based storytelling.

Use Three.js directly.

Do not migrate the project to React solely for the purpose of using React Three Fiber.

### GSAP

Use GSAP for:

* chapter transitions;
* camera position and target transitions;
* controlled reveal sequences;
* node opacity and scale transitions;
* edge highlighting;
* HTML panel entrances and exits;
* deterministic presentation playback.

Use ScrollTrigger only where useful.

Keyboard-based presentation navigation must remain the primary dependable control for the live demo.

### Cytoscape.js

Use Cytoscape.js for:

* 2D graph views;
* the full WebGL fallback;
* product discovery visualization;
* recipe intelligence visualization where 2D is clearer;
* deterministic graph layouts;
* path selection;
* graph interaction;
* exportable static graph representations.

### HTML and CSS

Use HTML and CSS for:

* all headlines;
* paragraphs;
* labels;
* query code;
* evidence panels;
* trace panels;
* tooltips;
* buttons;
* navigation;
* presenter notes;
* accessibility text;
* status indicators.

Do not render essential paragraphs or code as Three.js text.

## Optional

### D3.js

Use only if it meaningfully simplifies:

* timelines;
* scales;
* custom SVG paths;
* timestamp visualizations;
* custom 2D relationship diagrams.

Do not add D3 merely because it is popular.

### Lenis

May be used for smooth scrolling only if:

* it does not reduce accessibility;
* it does not interfere with keyboard navigation;
* it does not create scroll trapping;
* it can be disabled;
* the experience remains fully functional without it.

## Do not use

Do not use React or React Three Fiber in this version unless the existing project is already React-based.

Do not use Sigma.js unless there is a proven requirement to display thousands of graph entities.

FoodGraph needs semantic clarity for a small, curated evidence graph, not raw graph scale.

Do not use:

* physics engines;
* particle engines;
* heavy post-processing stacks;
* unnecessary shader libraries;
* large 3D model loaders;
* GLTF food assets;
* decorative sound engines;
* large UI frameworks;
* unnecessary state-management frameworks.

---

# 7. DELIVERY ARCHITECTURE

The current project may begin as a single HTML file.

It is acceptable to refactor the source into multiple files for maintainability, but the final presentation must remain easy to run.

Recommended structure:

```text
presentation/
  src/
    index.html
    styles/
      base.css
      presentation.css
      components.css
      fallback.css
    js/
      app.js
      presentation-controller.js
      navigation-controller.js
      scene-controller.js
      evidence-constellation.js
      graph-2d.js
      text2cypher-demo.js
      evidence-agent-demo.js
      accessibility.js
      performance.js
    data/
      foodgraph-demo-snapshot.json
      demo-scenarios.json
      graph-layouts.json
      evidence-certificates.json

  public/
    fallback/
      evidence-constellation.svg
      evidence-constellation.png
      product-discovery.svg
      recipe-evidence.svg

  dist/
    index.html
    assets/

  foodgraph-live-presentation.html
  foodgraph-live-presentation.backup.html
  run-demo.command
  run-demo.sh
  README-DEMO.md
  package.json
  vite.config.js
```

The exact structure may be adapted after inspecting the project.

However, deliver these guarantees:

* one obvious launch command;
* no dependency on an internet connection;
* no dependency on a CDN;
* a prebuilt `dist` version;
* a committed local snapshot;
* a fallback version;
* a short demo README;
* the original presentation backed up.

For macOS, provide an easy launcher such as:

```text
run-demo.command
```

It should start a local static server and open the correct page.

Do not rely on opening the final experience directly through `file://` if modules, fetch, or browser security restrictions could cause inconsistent behavior.

Use localhost.

Example:

```text
http://localhost:4173
```

The exact port may differ.

---

# 8. RUNTIME MODES

Implement two clear runtime modes.

# Mode A: Guaranteed Demo Mode

This is the default and recommended live-presentation mode.

It must:

* use the validated local snapshot;
* work without Neo4j;
* work without a network;
* use predefined demo questions;
* return deterministic answers;
* return deterministic traces;
* use deterministic graph layouts;
* use deterministic evidence certificates;
* avoid live model/API dependencies;
* avoid nondeterministic force simulations;
* avoid random animation timing.

Display a subtle mode indicator:

```text
VALIDATED SNAPSHOT
```

This is the mode that should be used during the competition or course presentation.

# Mode B: Local Live Mode

This is optional and secondary.

It may:

* connect to a local controlled backend;
* query local Neo4j;
* use a restricted read-only Neo4j account;
* validate generated Cypher;
* return results in the same format as the snapshot.

Display a mode indicator:

```text
LOCAL LIVE DATABASE
```

Never hide which mode is active.

If Local Live Mode fails, automatically return to Guaranteed Demo Mode and display a calm, non-alarming notice:

```text
Local database unavailable.
Continuing with the validated snapshot.
```

Do not expose stack traces to the audience.

---

# 9. DATA CONTRACT

Use a local data contract that can be consumed by:

* the presentation;
* the 3D scene;
* the Cytoscape fallback;
* the evidence panel;
* the Jupyter Notebook;
* the optional local backend.

Suggested structure:

```json
{
  "snapshot": {
    "id": "foodgraph_snapshot_2026_06_18",
    "database": "foodgraph",
    "source": "Open Food Facts",
    "capturedAt": "2026-06-18T09:42:11Z",
    "validatedAt": "2026-06-18T12:10:00Z",
    "version": "1.0.0"
  },
  "products": [
    {
      "id": "product_001",
      "name": "Example Chocolate Bar",
      "barcode": "0000000000000",
      "brand": "Example Brand",
      "facts": [
        {
          "id": "fact_ingredients_001",
          "field": "ingredients_text",
          "value": "Sugar, cocoa butter, whole milk powder...",
          "normalizedClaims": [
            {
              "type": "declares_ingredient",
              "value": "milk"
            }
          ],
          "sourceId": "source_off_001",
          "capturedAt": "2026-06-18T09:42:11Z"
        }
      ]
    }
  ],
  "sources": [
    {
      "id": "source_off_001",
      "name": "Open Food Facts",
      "type": "crowdsourced_database",
      "snapshotId": "foodgraph_snapshot_2026_06_18"
    }
  ],
  "questions": [
    {
      "id": "question_milk_001",
      "text": "Does this product declare milk?",
      "productId": "product_001",
      "answer": {
        "status": "supported",
        "text": "Yes. Milk is declared in the captured ingredients field.",
        "confidenceType": "direct_field_match"
      },
      "evidencePath": [
        "product_001",
        "fact_ingredients_001",
        "source_off_001",
        "foodgraph_snapshot_2026_06_18"
      ],
      "generatedCypher": "MATCH ... RETURN ... LIMIT 10",
      "validation": {
        "singleStatement": true,
        "readOnly": true,
        "boundedResult": true,
        "approvedLabels": true,
        "approvedRelationships": true
      }
    }
  ]
}
```

Adapt this schema to the real FoodGraph repository and existing data structures.

Do not fabricate actual product claims in the final demo without clearly marking them as sample data.

Prefer real validated snapshot data already included in the repository.

---

# 10. GRAPH LAYOUT STRATEGY

Do not rely on a continuously running force-directed simulation.

For presentation mode:

* precompute node positions;
* store positions in JSON;
* use deterministic layouts;
* animate only between known states;
* do not let nodes drift continuously;
* do not let the graph reorganize unpredictably;
* do not let the presenter lose the selected path.

Suggested semantic zones:

```text
Product:
front-left or origin layer

Fact:
central reasoning layer

Source:
right-side provenance layer

Time:
rear-right or timeline layer
```

Depth must encode meaning.

Do not use depth merely for decoration.

The direction of travel should generally be:

```text
Question
    ↓
Product
    ↓
Fact
    ↓
Source
    ↓
Time
    ↓
Evidence certificate
```

---

# 11. MAIN 3D SCENE: EVIDENCE CONSTELLATION

Create a main scene called:

# Evidence Constellation

This is the central interactive and visual component of the presentation.

Its job is to make the evidence path physically understandable.

It must contain at least these semantic node types:

* Product
* Fact
* Source
* Time

It may also contain:

* Question
* Query
* Tool
* Certificate
* Recipe
* Ingredient

However, keep the central evidence chain visually dominant.

## Initial visual state

The full scene should remain restrained.

Suggested initial visible entities:

* one selected Product node;
* four to eight Fact nodes;
* two to four Source or Snapshot nodes;
* two to four Time nodes;
* a limited number of dim context nodes.

Target:

```text
approximately 15–30 visible nodes
```

Do not display the entire database.

Avoid graph hairballs.

## Node differentiation

Do not differentiate entities only by color.

Use at least two signals for each semantic type.

Example:

```text
Product:
large circular or softly rounded node
label with product name

Fact:
hexagonal, pill, or thin card-like geometry
label with field name

Source:
square or document-like geometry
label with source name

Time:
ring, tick, or temporal marker
label with timestamp or snapshot
```

The exact geometry should remain elegant and minimal.

## Edges

Edges should:

* clearly indicate direction;
* use semantic labels;
* remain readable;
* support path highlighting;
* avoid excessive curvature;
* avoid continuous motion.

Possible relationship labels:

```text
HAS_FACT
DECLARES
CAPTURED_FROM
OBSERVED_IN
VALID_AT
SUPPORTED_BY
GENERATED_FROM
```

Use labels only where they remain readable.

## Live question interaction

Provide a small, controlled set of prevalidated demo questions.

Example:

```text
Does this product declare milk?
What source supports the ingredient field?
When was this information captured?
Which field produced this answer?
```

When a question is activated:

1. Dim all irrelevant nodes.
2. Keep irrelevant nodes visible at approximately 10–20% opacity.
3. Highlight the selected evidence path.
4. Animate the path in semantic order.
5. Show direction clearly.
6. Move the camera to frame the selected path.
7. Display the evidence panel.
8. Focus the relevant HTML control for accessibility.
9. Stop the animation in a stable final state.
10. Allow replay without reloading the page.

## Camera behavior

The camera must be cinematic but controlled.

Use:

* short, deliberate transitions;
* restrained perspective;
* narrow or moderate field of view;
* clear framing;
* predictable final positions;
* target-based camera movement;
* no uncontrolled orbiting;
* no sudden acceleration;
* no disorienting barrel rolls;
* no excessive zoom.

Do not expose unrestricted OrbitControls during the standard presentation.

An optional “Explore” mode may be added, but it must be clearly separated from presentation mode.

Presentation mode must always be recoverable with:

```text
R = reset scene
```

## Evidence panel

The evidence panel must be HTML.

Suggested structure:

```text
QUESTION
Does this product declare milk?

ANSWER
Yes. Milk is declared in the captured ingredients field.

FIELD
product.ingredients_text

MATCHED VALUE
“…whole milk powder…”

SOURCE
Open Food Facts

SOURCE TYPE
Crowdsourced food-product database

SNAPSHOT
foodgraph_snapshot_2026_06_18

CAPTURED AT
2026-06-18T09:42:11Z

EVIDENCE STATUS
Direct field match
```

Optional metadata:

```text
Record hash
Validation status
Data version
Graph entity IDs
```

The panel may contain tabs:

```text
Evidence
Generated Cypher
Trace
```

Default to `Evidence`.

Never require the audience to read small text inside the 3D canvas.

## Fallback behavior

The exact same evidence path must be available in:

1. Three.js 3D mode
2. Cytoscape 2D mode
3. Static SVG mode
4. Accessible textual mode

The fallback must not be an afterthought.

It must use the same data contract.

---

# 12. NARRATIVE CHAPTERS

Implement the presentation as ten narrative chapters.

Each chapter should have:

* a semantic purpose;
* a camera state;
* a graph state;
* an HTML content state;
* a transition-in;
* a stable reading state;
* a transition-out;
* a fallback representation.

Do not make every chapter visually busy.

Some chapters should be quiet and editorial.

---

## CHAPTER 1 — OPENING

Main message:

```text
AI can answer.
Can it prove?
```

### Visual state

* dark or restrained neutral background;
* Evidence Core centered;
* compact, mostly closed;
* limited internal structure visible;
* extremely subtle motion only;
* no graph overload.

### Sequence

1. Show “AI can answer.”
2. Pause.
3. Reveal “Can it prove?”
4. At the word “prove,” allow part of the Evidence Core to become transparent.
5. Reveal that an internal structure exists, but do not explain it yet.

### Purpose

Create curiosity.

Do not explain everything immediately.

### Accessibility

The full headline must exist as HTML text.

---

## CHAPTER 2 — THE TRUST GAP

Main concept:

A plausible answer is not yet an inspectable answer.

### Visual state

Show a clean answer card:

```text
Yes, this product contains milk.
```

Initially, it looks convincing.

Then reveal missing metadata:

```text
SOURCE: —
FIELD: —
CAPTURED AT: —
```

The answer card should visually detach from the evidence structure.

### Camera movement

Move past or around the answer card to reveal that no evidence path is connected behind it.

### Main message

Possible copy:

```text
A confident answer can still be impossible to audit.

Without a field, source, and time, the user cannot inspect where the claim came from.
```

### Purpose

Make the trust problem tangible.

Do not use 3D merely as decoration.

---

## CHAPTER 3 — THE EVIDENCE MODEL

Main concept:

```text
Product → Fact → Source → Time
```

### Visual state

The Evidence Core opens into four stable semantic layers.

Label them clearly:

```text
PRODUCT
FACT
SOURCE
TIME
```

### Sequence

1. Product layer moves into view.
2. Fact layer is revealed.
3. Source layer is revealed.
4. Time layer is revealed.
5. A complete path is highlighted.
6. The audience sees that the answer is not one object, but a chain.

### Main message

Explain:

* Product identifies what is being discussed.
* Fact identifies the concrete field or claim.
* Source identifies where the data originated.
* Time identifies the snapshot or capture moment.

### Important

This should be one of the strongest visual moments.

The audience should visually understand the anatomy of an answer.

---

## CHAPTER 4 — GROUNDED PRODUCT DISCOVERY

Main concept:

The assistant discovers products through grounded data, not untraceable guessing.

### Visual state

Transition from one Product node to a curated field of Product nodes.

Use a deterministic grid, arc, or layered map.

Do not use random floating objects.

Suggested question:

```text
Find breakfast cereals that declare no peanuts.
```

Use wording carefully.

If the source data only reports declared ingredients or allergens, do not imply complete absence or safety.

Prefer:

```text
Find products whose captured data does not declare peanuts.
```

or:

```text
Find products without a peanut declaration in the validated snapshot.
```

### Interaction

* Product nodes appear.
* Filter criteria become visible.
* Nonmatching nodes move backward or fade.
* Matching nodes remain.
* One product is selected.
* Its evidence structure opens.
* The camera follows the selected Product toward its Fact, Source, and Time nodes.

### Visualization technology

This chapter may use:

* Three.js for the cinematic transition;
* Cytoscape.js or DOM for controlled product exploration;
* the same snapshot data.

### Purpose

Show that discovery remains connected to evidence.

---

## CHAPTER 5 — SAFE TEXT2CYPHER

Main concept:

FoodGraph may generate a Cypher query, but it must show and validate it before execution.

### Layout

Use a split composition:

* graph or schema on one side;
* generated query on the other side;
* validation status underneath.

The code must be HTML, not WebGL.

### Required elements

Show:

```text
Generated query
```

Then the actual example Cypher.

Show validation checks:

```text
✓ single statement
✓ read-only clauses
✓ approved labels
✓ approved relationships
✓ bounded result
✓ execution timeout
```

Visually distinguish:

```text
GENERATED
VALIDATED
EXECUTED
```

Do not visually imply that generated text is executed immediately without inspection.

### Safe query rules

The demo architecture must communicate that the system:

* accepts one statement;
* parses the query;
* permits only approved read clauses;
* rejects mutation clauses;
* rejects unrestricted procedure calls;
* uses an allowlist for labels and relationships;
* enforces a result limit;
* enforces a timeout;
* uses a read-only database account;
* returns trace metadata.

Do not rely only on regex.

The presentation does not need to implement a complete production Cypher parser if the current repository does not contain one, but it must not falsely claim that a regex-only validator is production-safe.

Be transparent.

### Forbidden clauses in demo examples

Reject or visually mark examples containing:

```text
CREATE
MERGE
DELETE
DETACH DELETE
SET
REMOVE
DROP
LOAD CSV
FOREACH
CALL
```

Procedure calls may only be permitted through an explicit allowlist.

### Purpose

Demonstrate that explainability includes query safety, not only data provenance.

---

## CHAPTER 6 — THE EVIDENCE AGENT

Main concept:

The agent uses limited tools and produces a trace instead of acting as an unrestricted black box.

### Visual state

Use a controlled route through a small set of tool nodes.

Possible tools:

```text
resolve_product
inspect_fact
query_graph
retrieve_source
validate_timestamp
build_certificate
```

A small marker or pulse travels through the active tool sequence.

Do not use a decorative robot avatar.

### Trace panel

Use a clear HTML trace:

```text
01  resolve_product       completed
02  validate_question     completed
03  generate_query        completed
04  validate_cypher       completed
05  query_graph           completed
06  retrieve_evidence     completed
07  build_certificate     completed
```

Optional durations may be shown if they are from recorded, deterministic data.

Example:

```text
01  resolve_product       18 ms
02  query_graph           31 ms
03  evidence_lookup        7 ms
04  certificate_builder    4 ms
```

Do not fabricate performance claims.

Mark synthetic demo timings if they are illustrative.

### Certificate

Generate a visible evidence certificate containing:

* question;
* answer;
* product;
* supporting fact;
* source;
* timestamp;
* generated Cypher;
* validation status;
* trace ID;
* snapshot ID.

### Purpose

Show constrained agency and inspectability.

---

## CHAPTER 7 — RECIPE INTELLIGENCE

Main concept:

Evidence can propagate through a recipe chain.

Primary relationship:

```text
Recipe → Ingredient → Product → Fact → Source → Time
```

### Visual state

Transform or extend the existing graph.

Show:

* one Recipe node;
* a few Ingredient nodes;
* linked Product candidates;
* evidence paths for those products.

Do not attempt to show the entire recipe database.

Follow one clear branch first.

Then zoom out slightly to reveal that the same evidence structure can repeat for other ingredients.

### Main message

FoodGraph should not merely say:

```text
This recipe contains milk.
```

It should show whether that conclusion came from:

* an explicit recipe ingredient;
* a mapped product;
* an ingredient declaration;
* a captured source;
* a specific snapshot.

Represent uncertainty honestly.

Differentiate:

```text
Direct recipe ingredient evidence
Mapped product evidence
Inferred evidence
Unknown or incomplete evidence
```

Do not present inferred links as direct facts.

### Purpose

Show graph composability without losing provenance.

---

## CHAPTER 8 — LOCAL-FIRST MEMORY AND USER CONTROL

Main concept:

The system can remain useful and inspectable without depending on a remote network.

### Visual state

Create a visible boundary between:

```text
LOCAL
REMOTE
```

The remote side can fade or power down.

The local FoodGraph evidence structure remains active.

Show:

```text
VALIDATED SNAPSHOT
AVAILABLE

LOCAL NEO4J
OPTIONAL

JUPYTER NOTEBOOK
REPRODUCIBLE

NETWORK
NOT REQUIRED
```

### Important

Do not imply that every AI feature can operate offline unless that is true.

Clearly distinguish:

* local snapshot exploration;
* local Neo4j querying;
* notebook reproduction;
* optional remote model services.

### User-control concepts

Show that the user can inspect:

* active data source;
* active snapshot;
* query;
* evidence path;
* memory state;
* local/live mode;
* reset controls.

### Purpose

Show operational trust, not just data trust.

---

## CHAPTER 9 — VOICE-READY ARCHITECTURE

Main concept:

Voice is an input surface, not the source of truth.

### Visual state

Use a restrained waveform or text-transcription sequence.

Example:

```text
Voice input:
“Does this product declare milk?”
```

Then show:

```text
Transcribed question
↓
Validated intent
↓
Grounded graph query
↓
Evidence path
↓
Spoken answer with inspectable source
```

### Important

The demo must not depend on a live microphone.

Provide:

* a deterministic prerecorded interaction;
* a keyboard trigger;
* a text-input fallback;
* a clear indicator if live microphone mode is unavailable.

Do not make audio mandatory.

Do not autoplay disruptive sound.

### Purpose

Show that voice can access the same evidence-first architecture.

---

## CHAPTER 10 — CLOSING

Return to the initial Evidence Core.

The structure should now feel familiar.

The four layers reunite, but remain partially visible.

Main text:

```text
FoodGraph does not ask users to trust an answer.
```

Then:

```text
It gives them the path to inspect it.
```

Highlight one final evidence chain:

```text
Product → Fact → Source → Time
```

The final visual should be calm.

Do not end with excessive particles, explosions, confetti, or decorative effects.

The audience should remember the evidence path, not the animation technology.

---

# 13. SCROLL AND PRESENTATION NAVIGATION

The experience should support both:

* scroll-based exploration;
* deterministic keyboard-based presentation.

## Keyboard controls

Implement and document:

```text
ArrowRight / Space:
next chapter

ArrowLeft:
previous chapter

Home:
first chapter

End:
last chapter

1–9 and 0:
jump to chapter

F:
fullscreen

R:
reset current scene

E:
open or focus evidence panel

Q:
open generated query panel

T:
open trace panel

D:
toggle demo mode indicator or snapshot/live mode where available

M:
toggle motion-reduced presentation mode

2:
force 2D fallback mode

3:
attempt 3D mode

N:
toggle presenter notes

Escape:
close modal/panel or exit fullscreen as appropriate
```

Avoid conflicts with browser shortcuts.

## Chapter behavior

Each navigation action should:

* trigger one known transition;
* finish in a stable state;
* update progress;
* update URL hash if useful;
* remain reversible;
* avoid stacking duplicate animations;
* cancel or complete the previous timeline safely.

Use a central presentation state machine.

Suggested states:

```text
idle
transitioning
stable
interacting
fallback
error-recovered
```

Prevent rapid key presses from corrupting scene state.

---

# 14. PRESENTER NOTES

Preserve or improve presenter notes.

Notes should:

* remain hidden from the projected view;
* be toggleable;
* optionally open in a separate presenter window;
* show the current chapter;
* show the next chapter;
* show speaking cues;
* show demo controls;
* show fallback instructions;
* show the active mode;
* show the current snapshot ID;
* warn when running in 2D fallback.

Suggested speaking notes for each chapter should be concise.

Example:

```text
Chapter 3 cue:
“An answer becomes inspectable when we can move from the product, to the exact fact, to its source, and finally to the time it was captured.”
```

Do not let presenter notes increase the risk of the public presentation.

---

# 15. VISUAL DESIGN SYSTEM

Create a coherent design system.

The visual language should be:

* editorial;
* precise;
* modern;
* technical without becoming stereotypically cyberpunk;
* spacious;
* dark or neutral with strong contrast;
* calm during reading;
* dynamic only during meaningful transitions.

## Typography

Use highly readable system or locally hosted fonts.

Do not fetch fonts from Google Fonts or other remote services at runtime.

Use:

* large headlines;
* restrained line length;
* strong typographic hierarchy;
* accessible code typography;
* responsive `clamp()` sizing.

Suggested hierarchy:

```text
Display:
large, short statements

Chapter label:
small uppercase semantic label

Body:
short paragraphs, high contrast

Metadata:
monospace or tabular style

Code:
locally available monospace stack
```

## Color

Use a limited palette.

Possible semantic color roles:

```text
Product
Fact
Source
Time
Active path
Inactive context
Validated
Warning
Fallback
```

Do not rely on color alone.

Combine color with:

* shape;
* labels;
* icons;
* line styles;
* numbering;
* position.

## Surfaces

Use transparent or translucent panels carefully.

Avoid excessive glassmorphism.

Text backgrounds must remain readable on ordinary projectors.

Test against:

* lower contrast;
* washed-out projection;
* different gamma;
* 1080p displays;
* 1366×768 displays.

## Motion

Motion must be:

* deliberate;
* brief;
* smooth;
* reversible;
* skippable;
* reduced when requested.

Avoid:

* infinite decorative loops;
* excessive floating;
* constant parallax;
* camera shaking;
* random movement;
* nausea-inducing rotation;
* scroll hijacking;
* long unskippable entrances.

---

# 16. ACCESSIBILITY REQUIREMENTS

Accessibility is mandatory.

Implement:

* semantic HTML;
* correct heading order;
* meaningful button labels;
* visible focus states;
* keyboard navigation;
* ARIA labels where appropriate;
* accessible dialog behavior;
* focus management;
* reduced-motion support;
* non-color indicators;
* minimum readable contrast;
* text alternatives for graph states;
* a structured textual evidence path;
* a 2D fallback;
* a static fallback.

Use:

```css
@media (prefers-reduced-motion: reduce)
```

When reduced motion is active:

* camera transitions should become very short or instant;
* path animations should become state changes;
* no continuous ambient movement;
* no smooth-scroll dependency;
* chapter navigation must remain functional.

Provide a textual representation such as:

```text
Evidence path:

1. Product: Example Chocolate Bar
2. Fact: ingredients_text contains “milk”
3. Source: Open Food Facts
4. Snapshot: foodgraph_snapshot_2026_06_18
5. Captured at: June 18, 2026, 09:42 UTC
```

Important information must be readable by assistive technology without interpreting the canvas.

The canvas should have an appropriate accessible label, but it must not be the only representation.

---

# 17. PERFORMANCE REQUIREMENTS

The presentation should run smoothly on a normal laptop.

Target:

* fast startup;
* minimal loading;
* stable frame timing;
* no heavy asset downloads;
* no large 3D models;
* no continuous GPU usage when the scene is static;
* no excessive device-pixel-ratio rendering.

Recommended measures:

* cap renderer pixel ratio;
* pause or reduce rendering when the canvas is not changing;
* use on-demand rendering where practical;
* stop animation loops on static chapters;
* reuse geometries and materials;
* dispose unused GPU resources;
* avoid large transparent layers;
* avoid excessive post-processing;
* precompute graph layouts;
* prewarm critical shaders;
* initialize the scene before it becomes visible;
* lazy-initialize optional chapters;
* test without a discrete GPU.

Suggested pixel-ratio logic:

```js
Math.min(window.devicePixelRatio, 1.5)
```

Adapt after testing.

Do not make performance claims without measuring them.

---

# 18. WEBGL FAILURE AND FALLBACK STRATEGY

Implement explicit capability detection.

Do not assume WebGL is available.

## Level 1: Full 3D

When supported:

* render Three.js scene;
* enable camera transitions;
* enable evidence-path focus;
* keep HTML panels active.

## Level 2: 2D interactive fallback

If WebGL fails:

* initialize Cytoscape.js;
* use deterministic preset layouts;
* provide the same chapter states;
* highlight the same evidence paths;
* provide fit-to-path behavior;
* use the same evidence panel;
* preserve keyboard navigation.

## Level 3: Static SVG fallback

If canvas rendering fails or JavaScript is heavily restricted:

* show pre-generated SVG illustrations;
* show the current evidence path;
* preserve all editorial text;
* preserve query and trace panels.

## Level 4: Text-only accessible fallback

Provide semantic text for every chapter.

## Runtime recovery

Listen for WebGL context loss.

When context is lost:

1. prevent default browser handling where appropriate;
2. stop rendering;
3. switch to 2D mode;
4. display a subtle message;
5. preserve the current chapter;
6. preserve the selected question;
7. preserve the evidence panel;
8. do not reload the entire presentation.

Suggested message:

```text
3D rendering is unavailable.
The evidence view has switched to the 2D presentation mode.
```

Do not display technical error dumps to the audience.

---

# 19. TEXT2CYPHER SECURITY MODEL

The presentation must represent Text2Cypher responsibly.

Do not expose a browser endpoint that accepts arbitrary Cypher and executes it with unrestricted privileges.

Recommended architecture:

```text
User question
↓
Intent and entity resolution
↓
Cypher generation
↓
Cypher parser and validator
↓
Read-only allowlist
↓
Bounded local query
↓
Result normalization
↓
Evidence certificate
```

Validation should check:

* one query statement;
* no mutation clauses;
* no schema operations;
* no unrestricted procedures;
* approved labels;
* approved relationships;
* approved return shape;
* parameterized values;
* result limit;
* execution timeout;
* read-only database user;
* trace ID;
* safe error handling.

The presentation should visibly show:

```text
Generated query
Validated query
Read-only execution
Bounded result
```

Never display credentials.

Never place credentials in:

* HTML;
* JavaScript;
* JSON;
* source maps;
* repository history;
* query examples;
* screenshots.

If the current project contains exposed credentials, remove them and document the remediation.

---

# 20. JUPYTER NOTEBOOK INTEGRATION

Jupyter Notebook remains a reproducible demo surface.

The presentation should acknowledge that the same:

* snapshot;
* data contract;
* queries;
* evidence paths;
* outputs;

can be reproduced in the notebook.

Where possible, use shared files rather than duplicated mock data.

Suggested shared artifacts:

```text
data/foodgraph-demo-snapshot.json
data/demo-scenarios.json
data/evidence-certificates.json
```

The notebook should be able to:

* load the snapshot;
* inspect a product;
* run or display a query;
* reconstruct the evidence path;
* produce the same evidence certificate.

Do not make the presentation and notebook tell contradictory stories.

---

# 21. DEMO SCENARIOS

Create at least three deterministic demo scenarios.

Each scenario should include:

* user question;
* selected product;
* generated Cypher;
* validation result;
* graph result;
* evidence path;
* source;
* timestamp;
* trace;
* evidence certificate;
* fallback graphic state.

Suggested scenario categories:

## Scenario A: Direct ingredient declaration

```text
Does this product declare milk?
```

Evidence type:

```text
Direct field match
```

## Scenario B: Source inspection

```text
What source supports this ingredient information?
```

Evidence type:

```text
Source provenance lookup
```

## Scenario C: Snapshot time

```text
When was this product information captured?
```

Evidence type:

```text
Temporal provenance
```

Optional fourth scenario:

## Scenario D: Recipe path

```text
Why does this recipe appear to contain milk?
```

Differentiate:

* explicit recipe ingredient;
* mapped product claim;
* inference;
* incomplete evidence.

Do not make medical or safety claims.

---

# 22. COPY AND CONTENT STYLE

Keep writing concise.

Use short, strong editorial statements.

Avoid generic AI marketing language such as:

```text
revolutionary
game-changing
seamless
next-generation
cutting-edge
AI-powered innovation
```

Prefer precise language:

```text
The answer is linked to a concrete field.

The field is connected to its source.

The source is tied to a validated snapshot.

The query is visible and read-only.

The evidence path can be inspected.
```

Explain uncertainty.

Use terms such as:

```text
declared
captured
observed
supported
inferred
not available
not established
crowdsourced
validated snapshot
```

Avoid:

```text
guaranteed safe
definitively allergen-free
medically approved
always accurate
complete product truth
```

---

# 23. WHAT NOT TO BUILD

Do not build:

* floating 3D hamburgers;
* spinning fruit;
* stylized food particles;
* decorative molecule animations;
* a generic galaxy of thousands of nodes;
* neon cyberpunk tunnels;
* meaningless holograms;
* decorative AI brains;
* robot mascots;
* sci-fi HUD overlays with unreadable text;
* excessive bloom;
* chromatic aberration;
* glitch effects;
* frost effects copied from Igloo;
* lens dirt;
* heavy depth of field;
* permanent fog;
* uncontrolled post-processing;
* scroll-jacking that traps the user;
* mandatory audio;
* mandatory microphone access;
* random graph layouts;
* direct browser-to-Neo4j privileged access;
* arbitrary raw Cypher execution;
* runtime CDN dependencies;
* a solution that only works on the developer’s machine;
* an experience that becomes unusable without WebGL.

Do not imitate Igloo visually.

Use its narrative and interaction philosophy, not its specific visual effects.

---

# 24. IMPLEMENTATION APPROACH

Follow this sequence.

## Phase 1: Audit

Inspect:

* current HTML structure;
* current CSS;
* current JavaScript;
* navigation logic;
* notes logic;
* fullscreen logic;
* demo controls;
* assets;
* data sources;
* dependencies;
* potential exposed credentials;
* current performance issues;
* current accessibility issues.

Write a concise audit before major refactoring.

## Phase 2: Preserve

Create the backup.

Preserve all useful behavior.

Create a compatibility map:

```text
Existing feature
→ preserved implementation
→ improved implementation
```

## Phase 3: Architecture

Create:

* presentation state machine;
* chapter definitions;
* scene controller;
* camera-state definitions;
* data loader;
* fallback controller;
* accessibility layer;
* mode controller;
* error recovery.

## Phase 4: Static editorial layer

Implement all chapters as readable HTML before relying on Three.js.

The presentation should remain understandable with the canvas disabled.

## Phase 5: Three.js world

Build:

* Evidence Core;
* semantic layers;
* evidence nodes;
* relationship paths;
* camera states;
* chapter transitions;
* path selection;
* deterministic reset.

## Phase 6: Cytoscape fallback

Build the complete 2D equivalent.

Do not postpone this until the end.

## Phase 7: Demo data

Connect real validated snapshot data.

Build deterministic scenarios.

## Phase 8: Text2Cypher and trace UI

Implement visible query and validation states.

Do not create unsafe query execution.

## Phase 9: Accessibility and reduced motion

Verify keyboard-only operation.

Verify reduced-motion mode.

Verify text-only understanding.

## Phase 10: Performance and failure testing

Test:

* WebGL enabled;
* WebGL disabled;
* WebGL context loss;
* offline;
* Neo4j offline;
* slow device;
* reduced motion;
* projector resolution;
* fullscreen;
* rapid keyboard input;
* back/forward navigation;
* reload in the middle of a chapter.

## Phase 11: Documentation

Create:

* launch instructions;
* keyboard controls;
* fallback instructions;
* snapshot information;
* local-live-mode information;
* known limitations;
* emergency presentation procedure.

---

# 25. REQUIRED FILES AND DELIVERABLES

At the end, provide:

1. The implemented presentation.
2. Backup of the original presentation.
3. Source files.
4. Prebuilt offline `dist`.
5. Local data snapshot used by the demo.
6. Demo scenarios.
7. 2D fallback.
8. Static SVG or PNG fallbacks.
9. Launch scripts.
10. README.
11. A concise architecture document.
12. A list of modified files.
13. A list of preserved features.
14. A list of new features.
15. A list of known limitations.
16. A demo checklist.
17. An emergency fallback checklist.
18. Security notes for Text2Cypher.
19. Performance notes.
20. Accessibility notes.

---

# 26. ACCEPTANCE CRITERIA

The work is complete only when all of the following are true.

## Narrative

* The experience feels like one continuous journey.
* The ten original topics remain present.
* The central story is Product → Fact → Source → Time.
* The audience can understand why FoodGraph is evidence-first.
* The animations support the explanation.
* The ending clearly returns to inspectability.

## Visual

* The visual design is original.
* It is inspired by premium cinematic web storytelling without copying Igloo.
* It contains no decorative food models.
* It contains no meaningless sci-fi effects.
* Text remains readable.
* The graph does not become a hairball.
* Node types are distinguishable without relying only on color.

## Interaction

* Scroll navigation works.
* Keyboard navigation works.
* Fullscreen works.
* Presenter notes work.
* Reset works.
* Evidence panel works.
* Query panel works.
* Trace panel works.
* Chapter transitions do not overlap or corrupt state.
* Rapid input is handled safely.

## Three.js

* The scene uses one persistent renderer where practical.
* Camera transitions are deterministic.
* Evidence paths can be highlighted.
* The camera can focus on the selected path.
* The scene can reset.
* Rendering pauses or reduces when unnecessary.
* Important text is not rendered only inside WebGL.

## Offline

* The presentation works without a network.
* No CDN is required.
* Fonts are local or system-based.
* Demo data is local.
* The default mode does not require Neo4j.
* The `dist` build is pre-generated.
* One launch command is documented.

## Fallback

* WebGL failure is detected.
* A complete 2D version exists.
* A static version exists.
* A textual version exists.
* Context loss does not destroy the presentation.
* The current chapter and evidence selection survive fallback.

## Data and safety

* No credentials are exposed.
* No API keys are exposed.
* No unrestricted raw-Cypher endpoint exists.
* Generated Cypher is visible.
* Read-only validation is visible.
* Queries are bounded.
* Open Food Facts is identified as crowdsourced.
* No medical claims are made.
* No unsupported allergy-safety claims are made.
* Snapshot and capture time are visible.

## Accessibility

* Keyboard-only use is possible.
* Focus states are visible.
* Reduced motion works.
* Dialogs manage focus correctly.
* Evidence paths have text alternatives.
* Contrast is suitable for projection.
* The presentation remains understandable without the 3D canvas.

## Performance

* The presentation runs acceptably on an ordinary laptop.
* There are no unnecessary large assets.
* There is no permanent high-cost animation loop.
* Pixel ratio is capped.
* Graph layouts are deterministic.
* Initial loading is reasonable.
* The first 3D transition does not visibly compile or freeze.

---

# 27. EMERGENCY LIVE-DEMO STRATEGY

Build and document an emergency procedure.

The presenter should be able to recover quickly.

## Before presentation

Checklist:

```text
1. Start local server.
2. Open Guaranteed Demo Mode.
3. Confirm snapshot indicator.
4. Confirm chapter navigation.
5. Confirm fullscreen.
6. Confirm Evidence Constellation.
7. Confirm 2D fallback.
8. Disable operating-system notifications.
9. Confirm charger is connected.
10. Keep static fallback open in another tab.
```

## During presentation

Emergency keys:

```text
R:
reset chapter

2:
switch to 2D

Home:
return to opening

End:
jump to closing

Escape:
close overlays

F:
toggle fullscreen
```

## If Neo4j fails

Continue using the validated snapshot.

## If WebGL fails

Switch automatically to Cytoscape 2D.

## If animations fail

Use reduced-motion state transitions.

## If the local server fails

Provide a prebuilt backup that can be launched through an alternative simple static server.

## If all interactive rendering fails

Provide a static presentation mode with the full story and screenshots.

---

# 28. QUALITY BAR

The final result should feel like:

* a premium interactive editorial experience;
* a serious knowledge-graph product demonstration;
* a controlled live presentation;
* a transparent evidence inspector;
* a cinematic journey with a clear purpose.

It must not feel like:

* a Three.js experiment;
* a game;
* an art installation unrelated to the project;
* a generic portfolio site;
* a template;
* a cyberpunk dashboard;
* a random node graph;
* a technology showcase with no story.

The strongest audience reaction should be:

```text
I understand how the answer can be inspected.
```

Not:

```text
That animation looked expensive.
```

---

# 29. FINAL IMPLEMENTATION RESPONSE

After completing the work, provide a final report with this structure:

```text
1. Summary of the implemented experience
2. Existing functionality preserved
3. Main architectural decisions
4. Three.js scene structure
5. Chapter-by-chapter behavior
6. Evidence Constellation behavior
7. Offline and snapshot behavior
8. Text2Cypher safety behavior
9. Fallback behavior
10. Accessibility behavior
11. Performance behavior
12. Files created
13. Files modified
14. How to run the presentation
15. Keyboard controls
16. How to activate 2D fallback
17. How to use Guaranteed Demo Mode
18. How to use Local Live Mode
19. Known limitations
20. Recommended final rehearsal checklist
```

Do not only provide recommendations or pseudocode.

Inspect the existing project, implement the redesign, test it, and leave the repository in a runnable state.

When a design decision is ambiguous, choose the option that maximizes:

```text
clarity
stability
offline reliability
accessibility
evidence traceability
```

Do not choose the option that merely maximizes visual complexity.

The final guiding principle is:

> FoodGraph does not ask users to trust an answer. It gives them the path to inspect it.
