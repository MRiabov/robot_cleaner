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

**Merge order across the two "start now" plans:** developer-loop PR 1 first,
then docs-cutover PR 1. Developer-loop PR 1 is the only change that produces a
working gate; the glossary work cannot be verified without one. They then run in
plan order, with one forced exception: `AGENTS.md` is edited by developer-loop
PR 3 and rewritten by docs-cutover PR 5, so docs-cutover PR 5 lands last.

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
| Area taxonomy | settled in shape, open in detail | parts: `scene`, `simulation`, `runtime`, `policy`, `evaluation`, `kernel`, and the ML area (name open). `contracts/` and `orchestration/` dissolve; `cli/` and `scenarios/` become the composition root. Doc-only: `general-architecture`, `hardware`, `infrastructure`, `reference`, `todo`. The names come from the glossary; the package move is PRs 6-10. |
| Scene part location | **blocks the move map** | docs-cutover PR 2 nests `scene/` under `simulation/`; part-restructure PR 7 moves it to top level. 20,276 lines of content generation follow the answer. Recommendation: top level, because the content does not depend on the backend. |
| Type checker | revisit Decision 0008 | it was removed deliberately; returning it is an ADR amendment, not a tool addition |
| CircleCI | deferred | trigger: if 2,000 minutes/month or 2 vCPU binds |
| Anchor-to-frame scene model | conditional | start only if the integrity gate reports a high violation rate |

### Docs still unmapped

The cutover rule is now "enumerate the files, map each, then delete". These have
not been enumerated yet:

| Directory | Lines | Files | Note |
| --- | --- | --- | --- |
| `docs/evaluation/` | - | - | **the area does not exist yet, and that is the gap** - see below. The similarly named `docs/evaluations/` is m8 review evidence and is mapped in the next row. |
| `docs/decisions/` | 2,827 | 20 | destination rule decided (owning area `ADR.md`); the decision-to-area mapping table is not written |
| `docs/research/` | 2,793 | 11 | `procedural-environments/` to `reference/`; `hardware/base-internal-mass-layout/` to the hardware area, because its question is a hardware question |
| `docs/hardware/` | 983 | 1 | decided 2026-10-29: **stays an area of its own** - it maps nowhere else. Split at the 800-line warning. |
| `docs/product/prd.md` | 897 | 1 | becomes `product-prd.md`; over the 800-line warning, needs splitting |
| `docs/paper/` | 31 | 1 | decided: `reference/paper/` - background, not a requirement source |
| `docs/evaluations/` | 36 | 3 prose + 53 images | m8 review evidence; dies with `m8-*` once its acceptance criteria are extracted (docs-cutover PR 4) |

### Code with no document owner yet

| Code | Lines | Note |
| --- | --- | --- |
| `evaluation/` | 5,657 | **decided:** a part, with `features/{qualification,evidence}/`; it owns the 90% denominator |
| `simulation/rendering/` | 643 | **decided:** `simulation/infrastructure/`, behind `contracts/rendering/offline.py`; Blender is one optional implementation |
| `simulation/openusd/` | 6,107 | **decided:** `simulation/infrastructure/`; backend-neutral, with a fixture move and two sidecar field renames |
| `simulation/assets/` | 605 | held by the R2 decision |
| `orchestration/jobs/` | 643 | **decided:** `policy/features/job-sequencing/` |
| `policy/` | 834 | grows when `orchestration/jobs/` and the policy half of `evaluation/` move in; `policy/jobs/__init__.py` (46 bytes) is replaced, not moved |

`evaluation/` was the serious gap: the plan described the engine and the content
and said nothing about the system that decides whether a run succeeded. It is now
a part with the denominator owned once in `qualification`, because the P0 gate is
a measured 90% and that system is the instrument the whole milestone depends on.

### USD and Blender - decided 2026-10-29

**Keep OpenUSD and the renderer-neutral offline lifecycle. Blender is one
optional implementation, not the authority.**

Why: the useful part is the boundary, not the renderer.
`contracts/rendering/offline.py` already defines prepare / render / release, and
`BlenderOfflineRenderer` is one implementation. A later Cycles, Filament, or
cloud renderer implements the same three calls without touching callers. The USD
export authors from `scene.model` and makes no Genesis API calls, so it is not
Genesis-coupled; it was only living next to Genesis.

**Rejected:**

- **Authoritative Blender** (ADR 0016 as written). It puts an external
  executable on the acceptance path and requires the Blender-vs-simulator parity
  corpus. P0 does not need either.
- **Dropping both.** It removes the structured review imagery and the
  high-quality renderer seam for no structural gain, now that the USD path is
  already neutral.

**Consequences, all small:**

| Change | Where |
| --- | --- |
| `usd-core` and `openimageio` become a `render` extra. `usd-core` is transitive from `genesis-world[usd]` today and must be made explicit | dependency split, developer-loop PR 2 |
| `p1_fixture_geometry` and its digest move out of `simulation/genesis/geometry/` into the package that uses them | part-restructure PR 9 |
| `genesis_entity_name` / `genesis_locator` become `entity_name` / `entity_locator`; the validator follows | part-restructure PR 9 |
| The review constant `final_scene_offline.py` takes from `genesis/environment/review/street_base.py` moves to rendering | part-restructure PR 9 |
| `scripts/rendering/blender_worker.py` is the renderer's subprocess entry point, not a developer script; it moves under the renderer package | part-restructure PR 9 |
| ADR 0016 is recorded as **rejected**, keeping its measured PR #224 findings | docs cutover PR 3 |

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
| OpenUSD (one-way to Blender) | 6,107 | **fate undecided, but nearly neutral** - authors from `scene.model` with no Genesis API calls. The only module import is `stage.py` pulling a neutral fixture function that happens to live under `genesis/`; the sidecar fields `genesis_entity_name`/`genesis_locator` are Genesis-flavoured names. `usd-core` is transitive from `genesis-world[usd]` |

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
