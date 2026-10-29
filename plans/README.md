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
| Docs cutover | [oct-29/docs-cutover.plan.md](oct-29/docs-cutover.plan.md) | **start now** - PRs 1-5 | - |
| Part restructure | [oct-29/part-restructure.plan.md](oct-29/part-restructure.plan.md) | blocked on docs cutover | docs cutover PRs 1-5 |
| MuJoCo migration | not written | after developer loop | developer loop |
| Scene integrity | not written | parallel-safe | MuJoCo for visual confirmation |

Write the plan file when the initiative starts, not before. An initiative with
no plan file has not started. Do not pre-write plans for work that will be
re-planned anyway.

## Open and unmapped

Honest status as of 2026-10-29. Anything here is not decided, and should not be
treated as settled by a later reader.

### Decisions that are yours

| Item | State | Why it is open |
| --- | --- | --- |
| R2 asset store | park or keep | private bucket with credentials; contributes nothing to the P0 gate either way |
| ML area name | `ml/`, `ai-ml/`, or `policy/` | the repo uses all three today; the glossary (docs cutover PR 1) settles it |
| Area taxonomy | settled in shape, open in detail | `docs/` defines seven areas and `src/` is restructured to them (`contracts, scene, simulation, runtime, policy, evaluation, orchestration`), plus doc-only `hardware, infrastructure, reference, todo`. The names come from the glossary. The package move is the code arm of the docs cutover, ordered after it. |
| Type checker | revisit Decision 0008 | it was removed deliberately; returning it is an ADR amendment, not a tool addition |
| CircleCI | deferred | trigger: if 2,000 minutes/month or 2 vCPU binds |
| Anchor-to-frame scene model | conditional | start only if the integrity gate reports a high violation rate |

### Docs still unmapped

The cutover rule is now "enumerate the files, map each, then delete". These have
not been enumerated yet:

| Directory | Lines | Files | Note |
| --- | --- | --- | --- |
| `docs/evaluation/` | - | - | **does not exist yet, and that is the gap** - see below |
| `docs/decisions/` | 2,827 | 20 | destination rule decided (owning area `ADR.md`); the decision-to-area mapping table is not written |
| `docs/research/` | 2,793 | 11 | goes to `reference/`, not enumerated |
| `docs/hardware/` | 983 | 1 | decided 2026-10-29: **stays an area of its own** - it maps nowhere else. Split at the 800-line warning. |
| `docs/product/prd.md` | 897 | 1 | becomes `product-prd.md`; over the 800-line warning, needs splitting |
| `docs/paper/` | 31 | 1 | unassigned |
| `docs/evaluations/` | 36 | 3 | holds milestone review evidence that the `m8-*` deletions rely on |

### Code with no document owner yet

| Code | Lines | Note |
| --- | --- | --- |
| `evaluation/` | 5,657 | the qualification and evidence machinery - **this measures the 90% gate and has no area** |
| `simulation/rendering/` | 643 | camera and renderer backends; `simulation/` or `infrastructure/`? |
| `simulation/assets/` | 605 | held by the R2 decision |
| `orchestration/jobs/` | 643 | job sequencing that the architecture says belongs to `policy/` |
| `policy/` | 834 | `policy/jobs/__init__.py` is a 46-byte docstring |

The `evaluation/` row is the serious one. The plan describes the engine and the
content, and says nothing about the system that decides whether a run succeeded.
The P0 gate is a measured 90%, so that system is not infrastructure: it is the
instrument the whole milestone depends on.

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
