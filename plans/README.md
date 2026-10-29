# Plans

**Ephemeral, not canonical.** One dated directory per batch of plans. A batch
directory is deleted when its plans merge or are abandoned; the durable outcome
moves into `docs/`. `docs/` is the spec, never this folder.

The date is the batch date, not a deadline. Its only job is to make staleness
visible: a plan older than a few weeks is evidence that something was planned and
not done.

```text
plans/
  README.md            this convention
  oct-29/              the batch opened 2026-10-29
    developer-loop.plan.md
    docs-cutover.plan.md
    part-restructure.plan.md
```

Each plan owns its status, scope, open questions, and merge order. This file
describes the directory; it does not summarize the work. Read a plan's `Status`
line for its state, and its `Order and handoff` section for what must land first.

## Plan format

Copied from the working reference at `~/Work/job/RunAudit/runaudit/plans/`:

```markdown
# <Initiative> plan

Status (YYYY-MM-DD): what is actually true right now - merged, in flight,
blocked, and on which branch.

Context and decisions:
- [ADR entry](../../docs/<area>/ADR.md) - the decision this plan implements.
- [Area document](../../docs/<area>/<doc>.md) - the specification.

## PR 1 - <title>

Goal: one sentence, the observable outcome.

In scope: the files and behaviours.

Out of scope: what deliberately does not move yet.

Acceptance: commands that must pass, or a behaviour that must be observable.

## PR 2 - ...

## Order and handoff

Merge order, and what the next agent must not break.
```

Rules:
- Every PR is independently mergeable and leaves the branch green.
- Acceptance is a command or an observation, never "reviewed".
- A PR that only deletes is a valid PR, and preferred.
- The `Status` line is rewritten every time the plan is touched; it is the only
  part of a plan that is allowed to go stale without the plan being wrong.
- A plan may record a decision; it is a staging place, not the permanent home.
  Every consequential choice names where it will live - the owning feature's
  `ADR.md`, or `docs/decisions/NNNN-*` until the tree exists - and is transferred
  there before the plan is deleted. Plans are deleted; decisions are not.
