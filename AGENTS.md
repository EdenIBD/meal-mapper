# FoodGraph contributor instructions

## Mission

Deliver a small, grounded, queryable, auditable knowledge-graph assistant for a live course demonstration.

## Hard constraints

- Four contributors work from four laptops; every workflow must be reproducible from the repository.
- Neo4j runs locally in a database named `foodgraph`.
- The live demo uses a committed, validated data snapshot. Network refresh is optional and never required on stage.
- The Jupyter notebook remains a required reproducible demo surface. A local-only
  web workbench may complement it when it reuses the same read-only contracts,
  preserves the offline/reviewed fallbacks, and never exposes credentials or a
  raw-Cypher execution endpoint.
- Keep the schema small. Add a label, relationship, dependency, or abstraction only when a demo question requires it.
- Never commit `.env`, API keys, passwords, tokens, generated credentials, or notebook outputs containing secrets.
- Text2Cypher must expose the generated query and accept only read-only Cypher.
- Treat Open Food Facts as crowdsourced evidence, not nutritional or medical advice.

## Source of truth

- Scope and stop conditions: `docs/00_LOOP_SPEC.md`
- Global sequence and merge gates: `docs/01_GLOBAL_ROADMAP.md`
- Data and schema contracts: `docs/02_ARCHITECTURE.md` and `docs/03_DATA_CONTRACT.md`
- Individual ownership: `docs/roadmaps/`
- Work queue: `docs/07_ISSUE_BACKLOG.md`

## Contribution rules

- Branch from current `main`; use `data/*`, `graph/*`, `rag/*`, or `audit/*` branch prefixes.
- One issue per branch and one focused pull request per issue.
- Do not edit another workstream's owned files without coordinating in the PR.
- Pull or rebase from `main` before handoff; never force-push shared branches.
- A task is not done until its acceptance checks pass and the handoff notes name changed files and commands run.

## Definition of done

The project is complete only when a fresh laptop can create the environment, import the committed snapshot into local Neo4j, run the demo notebook top-to-bottom, answer the three canonical questions, show generated Cypher, and trace an answer to source and time.
