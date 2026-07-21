## Issue and owner

Closes #<!-- GitHub issue number -->

- FoodGraph ID: FG-
- Owner: P
- Milestone: M

## Change

<!-- What changed, why, and files/contracts affected. -->

## Acceptance evidence

<!-- Paste commands and concise pass/fail results. Do not paste credentials or secret-bearing logs. -->

```text
command:
result:
laptop/owner:
fixture hash (if relevant):
```

## Checklist

- [ ] Scope is limited to one issue and its acceptance criteria.
- [ ] Dependencies are merged to `main`; branch was rebased on current `main`.
- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] Relevant fixture/import/smoke/notebook checks pass.
- [ ] Data/schema/query contract changes are recorded in `docs/08_DECISIONS.md` and approved by affected owners.
- [ ] No `.env`, credential, token, secret, or secret-bearing notebook output is committed.
- [ ] Generated Cypher remains visible and read-only where applicable.
- [ ] Offline behavior and crowdsourced-data disclaimer remain intact where applicable.
- [ ] Handoff names changed files, checks run, known limitation, and next unblocked issue.

## Reviewer

<!-- State the highest-risk check you reran and its result. -->
