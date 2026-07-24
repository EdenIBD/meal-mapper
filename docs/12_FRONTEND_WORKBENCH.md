# Evidence Workbench

## Purpose

The Workbench is FoodGraph's primary live-demo surface. It makes the proof path visible instead of hiding it behind a chat transcript: question, retrieval, read-only graph traversal, cited answer and evidence stay on screen together. Jupyter remains the executable reference and emergency fallback.

## Architecture

`src/foodgraph/api.py` is a thin FastAPI adapter over the existing Python
services. The HTTP surface accepts natural-language Text2Cypher requests only;
the generated candidate must pass the read-only validator, schema allowlist and
Neo4j `EXPLAIN` gate before execution. Raw Cypher is not accepted from the
browser. The adapter does not hold duplicate graph rules or expose credentials.
`frontend/` is a Vite, React and TypeScript client.
`scripts/run_web_demo.py` starts both localhost processes and shuts them down
together.

| Workspace | API | Visible proof |
|---|---|---|
| Ask FoodGraph / Graph Explorer | `POST /api/search` | editable semantic search, vector-ranked products, selected graph neighborhood and evidence ledger |
| Query Lab | `POST /api/text2cypher` | editable natural-language question, generated read-only candidate, rejection state, `EXPLAIN` and returned rows |
| Evidence & Audit | authenticated `POST /api/audit` | direct product/allergen provenance check: verified `Product → Allergen → Fact → Source` proof or an explicit withheld outcome; source field, capture time, confidence and reviewed read-only traversal |
| Conversations | `POST /api/agent` | editable bounded live search→audit agent, stable IDs, trace and deterministic Evidence Record; replay remains available |
| Evaluation | `GET /api/evaluation` | fixture-matched unweighted score, per-family results, scoped retrieval metrics, live/replay method, reproducibility hashes and every retained failure with safe reason, anchor presence and candidate counts |

### Evidence & Audit response contract

`POST /api/audit` requires the local authenticated session. Valid targets return
HTTP `200` with `status: "verified"` (proof tuple plus reviewed traversal metadata)
or `status: "withheld"` (the entered target and one public reason code:
`product_not_found`, `allergen_not_declared`, or `provenance_missing`). A
withheld result never exposes Neo4j details and never claims physical absence.
Malformed targets return `422`; infrastructure failures use the generic API
error boundary. Audit activity records retain only the safe target, outcome and
public reason code.
| Data / System | `GET /api/meta` | snapshot identity, schema, vector runtime, models and safety boundaries |
| My workspace | `/api/auth/*`, `/api/me/*` | local account, draft/published recipes, preferences and private activity history |

## Interface model

The UI is an **evidence instrument**, not a chat wrapper. The obsidian **Query
Dock** is the only dominant control surface; a saffron **Evidence Signal**
continues from the prompt through the selected graph path and evidence ledger.
Green is reserved for gates that actually passed. A grouped sidebar separates
the primary workspaces from Trust and Data surfaces so evaluators can inspect
depth without crowding every screen.

- **Compact trust strip:** which gates passed on primary pages?
- **Proof spine on Evidence & Audit:** target, direct traversal and verification state; an Agent is explicitly not required.
- **Graph + inspector:** the strict audit proof path and the reviewed parameterized traversal that was executed or withheld—never generated Cypher.
- **Evidence ledger:** which stable IDs, source fields and capture times support the visible claim?

The accepted desktop shell uses a `232px` sidebar, a flexible workspace and a
`380px` evidence ledger where needed. The sidebar collapses to `68px` on
desktop and becomes a focusable drawer below `980px`. Content stacks below the
main canvas on tablet/mobile; graph nodes become readable cards below `720px`.
Long prompts, Text2Cypher tables and evidence cards remain usable without
horizontal document overflow.

## Run

From the repository root, with Neo4j and the Conda `environment` active:

```bash
cd frontend
npm ci
cd ..
python scripts/run_web_demo.py
```

Open `http://127.0.0.1:5173`. For a deterministic rehearsal use `python scripts/run_web_demo.py --offline`. Secrets remain in the Python process; the browser receives only typed result data.

## Presenter walkthrough

1. Start on **Ask FoodGraph**. Replace the preset with a short product
   question, run it, select a product and show that the graph and Evidence
   Ledger change together. Explain that semantic ranking is not a hidden
   boolean-query engine.
2. Open **Query Lab**. Ask a structured question, then show a safe direct
   Cypher query. Read the candidate, validator, `EXPLAIN` and returned rows.
   Demonstrate once that a write keyword is rejected and nothing executes.
3. Open **Evidence & Audit**. Enter a product code and one returned `en:*`
   allergen tag. Read the exact fact, source field, capture time and confidence.
4. Open **Conversations**. Run the committed replay, then ask “Show the source”
   or “Which of them declare milk?” to demonstrate bounded server-side context.
   Show Search → Audit, the deterministic answer and Evidence Record. Explain
   that sessions are process-local and limited to eight turns. Keep **Live
   model** for broader contextual continuations and Replay as the emergency path.
5. Open **Evaluation** and read the measured 32/32 evaluator-v4 result and the
   5/5 hybrid retrieval family. Explain that vector-only category precision is
   86%, while graph-constrained precision and source coverage are 100%. Use
   **Data & Sources** and **System** for evaluator questions; end on the
   boundary notice.

## Verification

```bash
cd frontend
npm run typecheck
npm run build
npm run check:react
cd ..
python -m pytest -q
python -m ruff check src tests scripts
```

The final browser pass covers all eight routes, editable input and success
output in the four executable workspaces, a rejected write query, graph
selection, Cypher/audit tabs, mobile drawer, URL history and keyboard Escape.
It checks 1440 desktop, 768 tablet and 375 mobile widths, document overflow,
console output and real Neo4j/API responses. The accepted visual direction is
recorded in `DESIGN.md`; the reference image remains a graph-geometry
reference, not a requirement to put every control on one screen.

## Deliberate boundaries

- localhost only; no deployment or authentication layer;
- no graph mutations and no raw-Cypher HTTP input; generated Cypher remains narrow, read-only and validation-gated;
- no medical, allergy-safety or physical-absence conclusions;
- arbitrary Ground questions fuse lexical and vector evidence when embeddings are available and fall back to the local lexical index offline; phrases are not silently converted into hard filters;
- Text2Cypher uses a schema-guided model plan and allowlisted compiler for supported query families; strict direct generation is withheld unless validation and Neo4j `EXPLAIN` pass;
- both agent modes are bounded to six model turns and six total tool calls; committed replay remains available for reproducibility, and visible answer prose is rendered deterministically from tool evidence;
- conversations use an opaque, process-local session with at most eight turns;
  explicit source, allergen-set and first-two comparison follow-ups resolve
  deterministically, while broader follow-ups require Live model and a fresh
  Search → Audit certificate;
- voice is optional and implemented through authenticated FastAPI proxies for ElevenLabs Scribe STT and certified TTS; text remains the no-provider fallback;
- the UI never becomes a second implementation of graph or safety rules.
