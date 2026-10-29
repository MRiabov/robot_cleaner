# Plans

**Ephemeral, not canonical.** One dated directory per batch of plans. A batch
directory is deleted when its plans merge or are abandoned; the durable outcome
moves into `docs/`. `docs/` is the spec, never this folder.

The date is the batch date, not a deadline. Its only job is to make staleness
visible: a `plans/` entry older than a few weeks is evidence that something was
planned and not done.

```text
plans/
  README.md            this index: the current batch and the format
  oct-29/              the batch opened 2026-10-29
    developer-loop.plan.md
    docs-cutover.plan.md
```

## Current batch - `oct-29`

| Initiative | Plan | State | Depends on |
| --- | --- | --- | --- |
| Developer loop | [oct-29/developer-loop.plan.md](oct-29/developer-loop.plan.md) | **start now** | - |
| Docs cutover | [oct-29/docs-cutover.plan.md](oct-29/docs-cutover.plan.md) | **start now** | - |
| MuJoCo migration | not written | after developer loop | developer loop |
| Scene integrity | not written | parallel-safe | MuJoCo for visual confirmation |

Write the plan file when the initiative starts, not before. An initiative with
no plan file has not started. Do not pre-write plans for work that will be
re-planned anyway.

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

## Facts that fixed the order

Measured, so they are not re-litigated:

| | lines | fate |
| --- | --- | --- |
| `simulation/genesis/` neutral files (58) | 13,246 | survive - move |
| `simulation/genesis/` coupled files (21) | 11,772 | replaced |
| of which the review harness | 7,969 | re-hosted; content survives |
| `tests/genesis/` | 9,883 | re-expressed |
| Genesis scripts (42) | 9,986 | deleted |
| scene generation | 20,276 | untouched |
| OpenUSD (one-way to Blender) | 6,107 | untouched |

`genesis` appears 4,004 times in 341 files, but only **212 are API calls**:
1,366 are docs, 772 are tests, 253 are scripts, and the rest of `src` is naming.
The rename is a script, not a rewrite.

## Not planned here

- **Model-backed policy and ML.** Gated on a simulator that runs, scenes that are
  correct, and a CI that reports honestly.
- **P2 hardware, fleet, operator apps.** Unchanged boundary.
- **Go.** Decided against, 2026-10-29. The portable carve-out is ~4.2k of 74k
  lines, and the modelling that looked portable is the most Python-bound part of
  the repository. It is not faster at the numerics - numpy already calls BLAS and
  vectorized C, which Go has no equivalent of - and "better typed" is ADR 0008's
  removed type checker, not a language property. A non-Python sub-step would
  need a decision record with a measured case.
