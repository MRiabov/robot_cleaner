# Plans

Ephemeral, not canonical. This file is the working cut of what happens next,
in vertical slices. A slice is deleted when it merges; its durable outcome moves
into `docs/`. Nothing here is a specification — `docs/` is the specification.

Read order for a new agent: this file, then `docs/README.md`, then the
`docs/<area>` file the slice names.

## Why this exists

The repository has 74k lines of `src`, 35k of tests, and 29k of docs, built in
979 commits over four weeks, and has never had a pass where anything was
brought to completion. The symptom is "everything is 60% good":

- CI cannot run a single job (zero registered self-hosted runners; 4,004
  `genesis` references across 341 files; a 8.5k-line compute platform).
- Verification of the 3D environment is photographic (7.9k lines of review
  renderers) rather than mechanical (a 657-line validator with no spatial
  predicate), so geometry defects survive.
- Docs are 49 development-task journals with 37 distinct status strings.
- The layer that owns the product gate (`policy/jobs/`) is a 46-byte docstring,
  while `orchestration/jobs/` does its job.

The cut below is ordered so that each slice is independently shippable and each
one is smaller than the anxiety it removes. Three of them are deletions.

## The cut

| # | Slice | Days | Unblocks | Deletes |
| --- | --- | --- | --- | --- |
| S0 | A gate that runs | 0.5 | everything | ~8.5k lines, 5 workflows |
| S1 | Docs and plans cut over | 1 | every future agent | ~20k doc lines |
| S2 | One command surface, layered deps | 0.5 | fast local loop | ~4k lines |
| S3 | Un-park the neutral code | 1 | halves the MuJoCo port | 0 (moves 13.2k) |
| S4 | MuJoCo adapter behind the same contracts | 4-6 | real iteration speed | replaces 11.8k |
| S5 | Geometric integrity gate | 1-2 | trustworthy scenes | 0 (adds ~300) |
| S6 | Re-prove the mechanisms | 3-4 | the P0 mechanism claims | 0 |
| S7 | Delete Genesis | 1 | the dependency budget | ~35k lines |
| S8 | Scene model: anchors to frames | 5-8 | the geometry bug *class* | conditional |

S0-S2 are two days of unblocking and depend on nothing. Do them before anything
else; every later slice is cheaper afterwards. S5 is parallel-safe with S4
because scene generation is simulator-neutral and predicates need no renderer.

### S0 - A gate that runs

**Outcome:** every PR gets a real pass/fail in under 15 minutes on a
GitHub-hosted runner.

**Work:** new `.github/workflows/ci.yml` on `ubuntu-latest` running
`uv sync --locked`, `just lint`, `just file-size`, `just test-general`,
`just test-environment-generation`. Disable the Salad reconciler, watchdog,
main-health, and qualification schedules. Move the Genesis and rendering lanes
behind `workflow_dispatch` so they stop sitting in `queued`.

**Why first:** ten of sixteen job definitions require a runner label that is not
registered, and 100% of control-plane jobs need it, including the reconciler that
would create it. The queue cannot heal itself. Nothing else in this file can be
verified until this lands.

**Removes after S7:** the whole Salad topology. This slice starts that.

### S1 - Docs and plans cut over

**Outcome:** `docs/` is the specification; an agent can find the owning document
for any change in two hops.

**Work:** replace the tree with the layout below. Delete the top-level
`docs/decisions/` pile: each of its 20 `NNNN-*.md` files becomes a numbered
entry in the `ADR.md` of the area that owns it. Every implementation playbook,
benchmark table, open-choices list, and milestone diary currently inside an ADR
moves to a slice in this file or to the owning `docs/<area>` document. Delete
`docs/development/tasks/` entirely; git keeps it. Cut `AGENTS.md` to under 100
lines of entry rules.

**ADR convention.** Every area directory carries its own `ADR.md`; a decision
is written in the narrowest directory that owns it, and `general-architecture/`
holds only decisions that genuinely cross areas. Each file is a flat numbered
list, append-only, never renumbered. One entry looks like this:

```markdown
03. **`readiness` names three unrelated concepts; disambiguate it** - Keep
    **evidence readiness** as the document state. Rename the source enum to
    **`Audit type`** and drop `readiness assessment` (decision 2). (2026-09-17)

    Why: one overloaded word meant a document state, a deleted audit type, and a
    service health check.

    Rejected: recording the map and deferring the code rename.
```

That is five to fifteen lines. No context section, no considered-options
section, no follow-up plan, no companion file. If an entry needs more than that,
it is not one decision - split it, or the overflow belongs in the area document.

`design-decision-record.md` is the sibling file for decisions about how
something behaves or looks rather than how it is built. This repository has no
UI, so the analyst here is operator- and motion-facing: what the operator sees,
how the robot moves, what a camera produces. Areas with no such surface omit the
file. Areas that have one use it instead of stuffing behaviour into `ADR.md`.

**Migration rule:** a decision that has been superseded is not deleted. Its
entry keeps the old decision and gains the date of the supersession, so the
reasoning survives the change.

**Do not:** translate the journals. A task doc that matters is expressed as a
slice in this file or a claim in `docs/`. Everything else is deleted.

### S2 - One command surface, layered deps

**Outcome:** `./run test`, `./run lint`, `./run sim`, `./run scene` and nothing
else. A base install is numpy + pydantic + structlog, not 144 packages.

**Work:** one `scripts/run` entrypoint with subcommands; delete the `Justfile`
(a five-line shim is acceptable for one release while CI is rewritten). Split
`[project.dependencies]` into base plus `sim` and `ml` extras. `torch` is
imported by zero `src/` files and one test - it is a transitive dependency of
`genesis-world` and leaves the base set now.

### S3 - Un-park the neutral code

**Outcome:** `simulation/genesis/` contains only Genesis.

58 of its 79 files (13,246 lines) never touch `gs.`; they are neutral code
parked in a simulator-named package. Move them to `simulation/environment/`,
`simulation/robot/`, `simulation/geometry/`, or `scene/`. Add a static gate that
fails if `simulation/` grows a second simulator directory.

**Why before S4:** it halves the surface the adapter replacement has to touch,
and it means the MuJoCo port is never written into a directory that is about to
be renamed.

### S4 - MuJoCo adapter behind the same contracts

**Outcome:** one residential scene builds, resets, and steps through the real
runtime loop on MuJoCo, faster than real time on the laptop, with one
`tests/mujoco/` E2E test.

**Work:** the 21 Genesis-coupled files (11,772 lines) and 212 `gs.` call sites
are replaced behind `get_genesis_module`-shaped seams. Physics comes from
`ResidentialSceneSpec`, never from OpenUSD. OpenUSD stays a one-way delivery
format to Blender; only `gs.morphs.USD` (2 call sites) dies.

### S5 - Geometric integrity gate

**Outcome:** a scene that floats an object or leaves a gap fails a test, on
every seed, not on one screenshot.

**Work:** ~300 lines of predicates inside `SceneValidator`: support
(rests on / penetrates by epsilon / explicitly anchored), pane containment in
facade, no daylight under any boundary or foundation member sampled per metre,
terrain-foundation overlap at every perimeter sample. Then run every seed and
fix what it reports.

**Note:** this is the slice that pays back the most per line. You bought 16.4k
lines of verification and it is a pile of PNGs.

### S6 - Re-prove the mechanisms

**Outcome:** the M3-R1 mechanism gates and the M5/M7 motion-backed reruns pass
on MuJoCo.

**Work:** model review, wheels, mast articulations, the elastic mast against
the existing 0.1127 m analytic oracle, the compliant brush re-expressed as a
tuft array, and runtime binding. Host the review harness (7,969 lines) on the
MuJoCo renderer: the camera portfolios, defect criteria, and review content
transfer; the renderer code does not.

### S7 - Delete Genesis

**Outcome:** the repository installs and runs without `genesis-world` or
`torch`; `genesis` occurrences in code are zero.

**Work:** delete `simulation/genesis/` (25,018), `tests/genesis/` (9,883), the
42 Genesis scripts (9,986), the Genesis CI tier, the cache manager, and the
lifecycle AST gate. Mark the M3-R1/M5/M7/M9 task documents superseded, then
delete them in S1's convention.

### S8 - Scene model: anchors to frames

**Conditional.** Start only if S5 reports a high violation rate across seeds.
Then and only then is the flat world-space model the cause: promote
`SceneAnchor.position` from absolute `Vec3` to owner-local offset resolved at
materialization, replacing the string-prefix repositioning in
`site/terrain.py` (`boundary.west.`, `house.`, `rear.`) with real attachment
constraints. Do not start this on a feeling.

## What gets thrown away with MuJoCo

Asked and answered, so it is not asked again:

| | lines | fate |
| --- | --- | --- |
| `simulation/genesis/` neutral files | 13,246 | **survive** - move (S3) |
| `simulation/genesis/` coupled files | 11,772 | **replaced** (S4) |
| of which the review harness | 7,969 | **re-hosted** (S6); content survives |
| `tests/genesis/` | 9,883 | re-expressed; assertions survive |
| Genesis scripts | 9,986 | **deleted** (S7) |
| scene generation | 20,276 | **untouched** |
| contract/scene model | 6,582 | **untouched** |
| OpenUSD | 6,107 | **untouched** - one-way to Blender |

Total deleted: **~35k lines**. Total thrown away in the sense of lost work:
roughly the review harness renderer and the USD-to-physics import path. The
4,004 `genesis` references are not a rewrite: 1,366 are docs (rewritten in S1),
772 are tests (re-proven in S6), 253 are scripts (deleted in S7), and of 1,388
in `src` only **212 are API calls**.

## Not in this plan

- **Model-backed policy and ML.** Deliberately last. It is gated on a simulator
  that runs, scenes that are correct, and a CI that reports honestly. Adding it
  now is how the repo arrived at 60%.
- **P2 hardware, fleet, operator apps.** Unchanged boundary.
- **Go.** The portable carve-out is ~4.2k of 74k lines, and the modelling that
  looked portable is the most Python-bound part of the repo.

## Target docs layout

```text
docs/
  README.md                    router: reading order + canonical references
  docs-conventions.md          how this tree is written
  development-principles.md    what a reviewed task is
  glossary.md                  the only place names are coined
  product-prd.md               the job, the gate, in/out of scope
  general-architecture/        decisions that cross every area
    README.md
    ADR.md                     numbered entries, append-only
    module-layout.md
    package-boundaries.md
    ci-cd.md
    testing.md
    verification.md            predicates > pictures
  infrastructure/
    README.md
    ADR.md
    compute.md                 runners, dispatch, artifacts
    assets.md                  R2 store, provenance, licensing
    rendering.md               Blender offline, camera backends
  simulation/
    README.md
    ADR.md
    design-decision-record.md  motion and camera behaviour
    backend-mujoco.md
    scene-model.md
    scene-generation.md
    robot-description.md
    sensors.md
    evidence.md
  ml/
    README.md
    ADR.md
    policy.md
    perception.md
    data.md
  reference/
    residential-typology.md    the Dublin/Tralee research, moved here
  todo/                        ephemeral action points, deleted when done
plans/                         this folder, ephemeral
```

Every area directory carries its own `ADR.md`, and its own
`design-decision-record.md` only where it has a behaviour or appearance surface
to decide about. A nested area (for example `simulation/scene/`) gets its own
pair for the same reason and only when it has decisions of its own. This is the
RunAudit rule: one decision, one owning directory, never a central decisions
pile.

`features/` is deliberately absent: there is one product and no feature
inventory yet. `simulation/` and `ml/` are vertical by capability, not by
milestone. Milestone numbering does not appear in this tree.
