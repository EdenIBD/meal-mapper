# FoodGraph Multi-Page Workspace — Loop Spec and Roadmap

## Loop Spec

- **Objective:** transform the current single-screen Evidence Workbench into a
  coherent multi-page FoodGraph product where graph search is the primary
  experience and query, audit, evaluation, data and system details remain
  inspectable without crowding every screen.
- **Success / stop condition:**
  - the application has a responsive, keyboard-accessible sidebar;
  - `Ask FoodGraph`, `Conversations`, `Graph Explorer`, `Query Lab`,
    `Evidence & Audit`, `Evaluation`, `Data & Sources` and `System` are distinct
    navigable pages;
  - the current Ground, Query, Audit and Agent API flows remain functional;
  - Proof Pipeline is visible only where a proof trace is useful;
  - Schema Plan is moved to System;
  - desktop, tablet and mobile layouts have no horizontal overflow;
  - TypeScript, production build, Python tests and browser interaction checks
    pass.
- **Non-goals:**
  - no production deployment, GitHub push, merge or branch replacement;
  - no Neo4j schema/data mutation;
  - no arbitrary write-Cypher support;
  - no ElevenLabs/Onlim integration in this iteration;
  - multi-turn memory was outside this shell iteration; it is implemented and
    verified separately by `docs/14_CONVERSATIONAL_AI_LOOP_SPEC.md`.
- **Known facts:**
  - React 19 + Vite is the existing frontend;
  - the current Ground, Query, Audit and Agent flows call the local FastAPI
    backend and Neo4j database;
  - `DESIGN.md` defines the obsidian Query Dock, saffron Evidence Signal and
    restrained scientific-instrument visual language;
  - FoodGraph must remain grounded, queryable and auditable for a live
    university demonstration.
- **Open assumptions:**
  - `Ask FoodGraph` is the default page;
  - page navigation uses a dependency-free URL hash until a server router is
    justified;
  - `Conversations` initially exposed the bounded one-shot agent; the completed
    follow-up loop now adds bounded process-local sessions without changing the
    page architecture;
  - the sidebar collapses into a mobile drawer rather than shrinking every
    label.
- **Context to load:**
  - `AGENTS.md`, `DESIGN.md`, `docs/00_LOOP_SPEC.md`,
    `docs/12_FRONTEND_WORKBENCH.md`;
  - `frontend/src/App.tsx`, existing components, API types and CSS;
  - Teo Loop Engineering, UI Default Stack and UI Verification rules.
- **Risk gates / approvals:**
  - ask before production deploy, GitHub mutation, credentials, vendor voice
    calls, database mutation or new write endpoints;
  - generated Text2Cypher remains validation-gated and raw Cypher is not accepted over HTTP.
- **Execution loop:**
  1. record the information architecture and design-system changes;
  2. create the application shell and page navigation;
  3. move existing functional surfaces into their correct pages;
  4. add honest overview/system/evaluation surfaces from existing runtime data;
  5. verify every live flow and responsive breakpoint;
  6. repair from browser/test evidence;
  7. run the session audit and leave the local demo in a verified state.
- **Memory / run log:** this document is the canonical run plan. Durable design
  decisions are also added to `DESIGN.md`.

## Global Information Architecture

### Workspace

1. **Ask FoodGraph** — concise grounded answer, selected graph path, product
   results and evidence access.
2. **Conversations** — evidence-agent conversation surface, prepared for later
   voice input/output.
3. **Graph Explorer** — graph-first workspace with search, selection, evidence
   and generated traversal.
4. **Query Lab** — natural-language Text2Cypher with visible validation and `EXPLAIN`.

### Trust

5. **Evidence & Audit** — explicit product/allergen trace, complete proof
   pipeline, source, time and execution trail.
6. **Evaluation** — evaluation gates, reproducibility contract and benchmark
   orientation.

### Data

7. **Data & Sources** — snapshot identity, source, scale, provenance and data
   limitations.
8. **System** — graph schema, Neo4j/vector status, active models and safety
   policy.

## Delivery Phases

### Phase 1 — Product shell

- Add grouped sidebar navigation, active state, compact mode and mobile drawer.
- Add URL-hash deep links without a router dependency.
- Keep connection status and settings in the global header.

### Phase 2 — Primary experiences

- Make Ask FoodGraph the default page.
- Move the full graph workspace to Graph Explorer.
- Keep Query Lab executable in both Ask and Cypher input modes.
- Present the bounded agent as a conversation foundation without claiming
  unsupported memory.

### Phase 3 — Trust and system surfaces

- Move Proof Pipeline to Evidence & Audit.
- Replace the permanent pipeline on primary pages with a compact trust strip.
- Move Schema Plan to System.
- Add Evaluation and Data & Sources using verified runtime metadata and
  documented contracts.

### Phase 4 — Product polish

- Add keyboard focus, mobile drawer behavior, reduced-motion support and clear
  empty/loading/error states.
- Verify graph, ledger, code inspector and tables at 375, 768 and desktop
  widths.

### Phase 5 — Future Conversational AI

- Add server-side conversation sessions and explicit context references.
- Add streaming tool events.
- Add speech-to-text and text-to-speech behind a provider adapter.
- Evaluate ElevenLabs and Onlim only after the text conversation contract is
  stable.

## Verification Matrix

| Risk / requirement | Check | Hard gate |
|---|---|---|
| Existing frontend remains type-safe | `npm run typecheck` | yes |
| Production bundle builds | `npm run build` | yes |
| Backend contracts remain stable | full `pytest` suite | yes |
| Navigation works | browser walk through every page | yes |
| Ground, Query, Audit and Agent still execute | browser + API checks | yes |
| No horizontal overflow | 375 / 768 / desktop browser checks | yes |
| Keyboard and focus remain usable | Tab/Enter/Escape checks | yes |
| No console errors | browser console inspection | yes |
| Voice provider integration | optional ElevenLabs backend proxy | yes |
