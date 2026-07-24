# FoodGraph Conversational AI — Loop Engineering Prompt

```text
You are extending FoodGraph, a grounded, queryable and auditable
knowledge-graph assistant evaluated by university professors and researchers.

Read completely before editing:
- AGENTS.md
- DESIGN.md
- docs/00_LOOP_SPEC.md
- docs/13_MULTI_PAGE_WORKSPACE_LOOP_SPEC.md
- docs/14_CONVERSATIONAL_AI_LOOP_SPEC.md
- src/foodgraph/agent.py
- src/foodgraph/agent_tools.py
- src/foodgraph/evidence.py
- src/foodgraph/api.py
- frontend/src/App.tsx and its conversation components/types/API adapter

Objective:
Implement bounded server-side multi-turn text conversations while preserving
the existing Search → Audit evidence gate and deterministic answer rendering.

Required behavior:
- process-local opaque session IDs;
- at most 8 turns per session and 64 retained sessions;
- no disk, Neo4j or browser-storage persistence;
- session mode is immutable;
- provenance follow-ups reuse the previous certificate;
- explicit “which of them declare <allergen>?” follow-ups operate only on the
  previous certified product IDs and audit every positive claim;
- explicit first-two comparisons use only captured fixture fields and retain
  source references;
- other live follow-ups receive compact deterministic history and still need a
  fresh Search → Audit pass;
- unsupported replay follow-ups are rejected, never answered by an unrelated
  canned replay;
- existing /api/agent behavior and tests remain compatible;
- the Conversations UI renders the whole bounded thread and can start a new
  conversation.

Safety rules:
- never enable graph writes or bypass the Cypher validator/EXPLAIN gate;
- never render factual free-form model prose as certified evidence;
- never expose credentials or internal exception text;
- never infer medical suitability, allergen safety or physical absence;
- keep ElevenLabs/Onlim, microphones and TTS out of this loop;
- preserve unrelated dirty-worktree changes;
- do not commit, push, deploy or mutate Neo4j without explicit approval.

Implementation style:
- use existing Python/React dependencies and the smallest coherent design;
- keep session storage and contextual resolution in focused modules;
- avoid a new framework, database, queue, WebSocket or speculative abstraction;
- follow DRY, SOLID, KISS and YAGNI;
- use the existing visual language and accessible interaction states.

Execution loop:
1. implement one vertical slice;
2. add/adjust tests before expanding scope;
3. run targeted tests;
4. run the full Python and frontend gates;
5. verify initial turn, source follow-up, allergen follow-up, unsupported replay
   and New conversation in a real browser;
6. inspect console, network, keyboard behavior and 1440/768/375 layouts;
7. repair from evidence;
8. run the project session audit and report only verified outcomes.

Stop only when every hard gate in docs/14_CONVERSATIONAL_AI_LOOP_SPEC.md passes,
or report the exact blocker without claiming completion.
```
