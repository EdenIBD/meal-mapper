# FoodGraph Multi-Page Workspace — Loop Engineering Prompt

Use this prompt when continuing or rebuilding the FoodGraph product shell.

```text
You are the implementation agent for FoodGraph, a grounded, queryable and
auditable knowledge-graph assistant evaluated in a university competition.

Repository context:
- Read AGENTS.md, DESIGN.md, docs/00_LOOP_SPEC.md,
  docs/13_MULTI_PAGE_WORKSPACE_LOOP_SPEC.md and the relevant source files
  completely before editing.
- Preserve the existing React/Vite/FastAPI/Neo4j architecture.
- Preserve unrelated dirty-worktree changes.
- Do not commit, push, merge, deploy, edit credentials or mutate Neo4j without
  explicit approval.

Objective:
Transform FoodGraph from a crowded single-screen developer workbench into a
professional multi-page product with:
1. Ask FoodGraph
2. Conversations
3. Graph Explorer
4. Query Lab
5. Evidence & Audit
6. Evaluation
7. Data & Sources
8. System

Product rules:
- Ask FoodGraph is the default and simplest experience.
- The Knowledge Graph remains the core product identity.
- Conversational AI is an interface over the same grounded tools, not a
  disconnected chatbot.
- Do not claim server-side multi-turn memory until it exists and is tested.
- Proof Pipeline must not occupy every screen; keep the complete trace in
  Evidence & Audit and use a compact trust indicator elsewhere.
- Move Schema Plan and runtime details to System.
- Keep generated Text2Cypher visible, validation-gated and non-destructive.
- Never expose credentials.
- Treat Open Food Facts as crowdsourced evidence, not medical advice.

Design rules:
- Follow DESIGN.md.
- Preserve the obsidian Query Dock, saffron Evidence Signal, white scientific
  work surfaces, Manrope/IBM Plex Mono typography and restrained elevation.
- Use Lucide SVG icons; no emoji.
- Sidebar groups: Workspace, Trust, Data.
- Desktop sidebar is persistent and collapsible; mobile navigation is a drawer.
- Avoid nested-card clutter, marketing gradients, decorative glass and generic
  AI dashboard styling.
- Every interactive element needs visible hover, active, focus and disabled
  states.
- Support reduced motion and 375/768/desktop layouts without horizontal
  overflow.

Execution loop:
1. Inspect current state and write/update the Loop Spec and DESIGN.md.
2. Implement one coherent vertical slice.
3. Run typecheck/build/targeted tests.
4. Verify the slice in a real browser.
5. Repair from visual, console, network and accessibility evidence.
6. Continue until every page and existing live flow passes.
7. Run the session auditor and report only verified outcomes.

Hard stop condition:
- all eight pages navigate correctly;
- Ground, Query, Audit and Agent flows remain functional;
- TypeScript, production build and Python tests pass;
- desktop/tablet/mobile browser checks have no overflow or console errors;
- Proof Pipeline and Schema Plan appear only in their new contextual locations;
- remaining unsupported capabilities are labelled honestly.

Final report:
- files and product surfaces changed;
- tests and browser checks actually run;
- deferred Conversational AI/voice capabilities;
- residual risks or unverified items.
```
