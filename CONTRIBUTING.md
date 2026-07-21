# Contributing to FoodGraph

This repository is optimized for four contributors and a short demo sprint. GitHub issues and pull requests are the work log; `main` must remain demoable.

## Workstreams

| Owner | Workstream | Branch prefix |
|---|---|---|
| P1 | snapshot, normalization, data validation | `data/` |
| P2 | Neo4j schema, import, indexes | `graph/` |
| P3 | retrieval, Text2Cypher, grounded answers | `rag/` |
| P4 | provenance, notebook integration, audit/release | `audit/` |

Names can be assigned to P1-P4 in the GitHub project without changing these contracts. Ownership means first reviewer and conflict resolver, not exclusive access.

## Issue to merge

1. Pick an unblocked item from `docs/07_ISSUE_BACKLOG.md`, assign it, and comment `Claimed by P#`.
2. Start from current `main`:

   ```bash
   git switch main
   git pull --ff-only
   git switch -c data/FG-001-short-slug
   ```

   Use the prefix for your workstream and the issue ID in every branch name.
3. Keep one issue per branch and one focused pull request per issue. Small commits are preferred; use imperative commit subjects.
4. Before handoff, update from `main` and run the issue acceptance checks:

   ```bash
   git fetch origin
   git rebase origin/main
   python -m unittest discover -s tests -v
   ```

5. Open a pull request with the template. Link the issue with `Closes #<number>` and record exact commands and results.
6. Obtain one approval from a contributor other than the author. Contract changes also require the affected workstream owner.
7. Squash-merge only after required checks pass. Delete the branch after merge.

Do not push directly to `main`, merge a red build, self-approve, or force-push a shared branch.

## Shared-file and conflict rules

The final notebook, `environment.yml`, `README.md`, `.env.example`, and files in `docs/` are shared. Before editing one, announce the file and issue in the relevant GitHub issue. Only one open pull request may modify a shared file at a time.

If a conflict occurs:

1. stop editing and notify both issue owners;
2. the file's workstream owner rebases and resolves it locally;
3. preserve both intended behaviors—never accept an entire file with `--ours` or `--theirs` without review;
4. rerun the affected checks and request a fresh approval.

Schema or data-contract changes are proposed first in `docs/08_DECISIONS.md`. Downstream code must not merge until the decision and contract change merge.

## Required local checks

Run the checks relevant to the change and list them in the pull request:

```bash
python scripts/validate_fixture.py
python -m unittest discover -s tests -v
python scripts/smoke_test.py
```

`smoke_test.py` requires the local `foodgraph` database. Import changes must also run `python scripts/import_graph.py` twice and demonstrate unchanged node and relationship counts. Notebook changes follow `docs/05_TEST_PLAN.md`.

Never commit `.env`, passwords, API keys, tokens, generated credentials, or notebook outputs containing them. Results are exploration of crowdsourced label data, not medical or nutritional advice.

## Handoff

A handoff comment contains: issue ID, branch/PR link, changed files, commands with pass/fail results, known limitation, and the next unblocked issue. A task is not done until its acceptance checks and dependency gates pass.
