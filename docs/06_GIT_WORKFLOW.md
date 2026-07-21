# Git and GitHub workflow

## Repository policy

`main` is the only integration branch and must remain demoable. Configure GitHub branch protection to require a pull request, one approval, resolved conversations, and passing tests; block force pushes and branch deletion. Use squash merge. No long-lived develop branch is needed.

## Branches and pull requests

| Workstream | Pattern | Example |
|---|---|---|
| P1 data | `data/FG-###-slug` | `data/FG-001-curate-fixture` |
| P2 graph | `graph/FG-###-slug` | `graph/FG-004-idempotent-import` |
| P3 assistant | `rag/FG-###-slug` | `rag/FG-008-cypher-guard` |
| P4 audit/integration | `audit/FG-###-slug` | `audit/FG-011-demo-notebook` |

One issue maps to one branch and one pull request. Draft pull requests are encouraged for early contract review, but merge only when acceptance checks pass. PRs should normally stay below 400 changed lines excluding fixture data and notebooks; split unrelated work rather than bypassing review.

## Daily integration loop

1. **Claim:** assign and comment on an unblocked backlog issue.
2. **Sync:** branch from current `main`.
3. **Build:** commit only the issue scope; never include local `.env` or generated notebook output.
4. **Check:** run issue-specific acceptance and standard unit tests.
5. **Rebase:** `git fetch origin`, then `git rebase origin/main`.
6. **Review:** open the PR, fill all template evidence, and request the paired reviewer.
7. **Merge:** squash after approval and green gates; immediately announce newly unblocked issues.

Default review pairs are P1 ↔ P2 and P3 ↔ P4. A change crossing a contract is reviewed by every affected owner. The PR author never approves their own PR.

## Integration order

Merge in dependency order from `docs/07_ISSUE_BACKLOG.md`. The critical path is:

`FG-001 → FG-002 → FG-003 → FG-005 → FG-007 → FG-008 → FG-011 → FG-012 → FG-013 → FG-014`

Parallel work may use contract-compliant test doubles, but code depending on a changed schema or fixture cannot merge before its dependency. P4 is release coordinator and may pause merges during integration or freeze; this does not allow bypassing review.

## Collision protocol

Shared files are serialized using a GitHub issue comment: `LOCK <path> for FG-### until <time>`. Locks expire after 60 minutes unless renewed. Do not start a competing edit while a lock is active.

For conflicts, the owner of the affected workstream resolves after speaking with both authors. Rebase; do not merge `main` into the feature branch. Never force-push a branch another person is using. After resolution, rerun affected checks and obtain a new approval.

## Contract changes

Data fields, labels, relationships, vector dimensions, script interfaces, canonical questions, and notebook-visible outputs are contracts. Propose a decision in `docs/08_DECISIONS.md`, name impacted issues, and obtain affected-owner approval before implementation merges. Urgency is not permission for silent contract drift.

## Release protocol

At feature freeze, P4 posts the candidate commit SHA and fixture hash. From then until the demo:

- only a pull request that repairs a failed hard gate may merge;
- the fix needs its owner plus one reviewer;
- the complete affected gate and clean notebook run are repeated;
- every laptop checks out the same candidate SHA; no local patches are allowed;
- if the candidate regresses, return to the last fully verified SHA.

After the offline rehearsal and FG-014 gate, tag the exact commit `demo-v1`. Repository publishing, visibility changes, and GitHub release creation are team actions, not automatic consequences of this workflow.
