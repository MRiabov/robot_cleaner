# Testing

How the repository is tested, which tier owns which test, and what a passing
test proves. These tests run in CI; the acceptance a person performs is the
feature's own `manual-verification.md`, whose rules are in
[manual verification](verification/manual-verification.md). The commands that
check a change are in
[docs and code quality checks](verification/docs-and-code-quality-checks.md),
and the tools are in [the stack](stack.md).

## Tiers

Every test belongs to exactly one tier. A tier is a separate CI job with its own
budget, so a change routes to the smallest tier that can fail because of it.

| Tier | Holds | Budget |
| --- | --- | --- |
| general | unit and integration tests that never start a simulator | 30 s per phase |
| environment-generation | tests that build a complete generated scene or corpus | 30 s per phase, four workers |
| mujoco | tests that build, reset, step, or observe the MuJoCo backend | 30 s per phase, one worker, no rendering |
| policy qualification | evaluation runs that produce a counted result, run on demand | set by the run |

A test is in the general tier because it imports no simulator API. A test that
constructs, builds, or steps a scene belongs to the environment-generation, the
mujoco, or the policy qualification tier even when its assertion is about a
simulator-neutral output. The mujoco tier owns the backend's owning document
[the MuJoCo backend](../simulation/backend-mujoco.md) and installs the `sim`
extra; it runs one worker because one physics description owns a process. What a
test imports decides its tier, and the tier is the first segment of its path:
`tests/<tier>/...`. Below that tier the path mirrors `src/robot_cleaner/`, which
[the conventions](../docs-conventions.md#epics-and-features) require. A
directory move never changes a test's tier.

## What each test type proves

| Type | Where it lives | What it proves |
| --- | --- | --- |
| unit | beside the code it exercises | one rule, in isolation |
| integration | a feature's `testing.md` | the feature against its real stored data |
| end-to-end | a feature's `testing.md` | the whole path with only an external paid endpoint replaced by a fake |
| evaluation | an epic's `experiments/`, or a policy qualification run | a measured capability, never a unit's correctness |

A test proves only what it asserts. A passing unit test is not a job result, a
schema-valid stub is not delivered behaviour, and a render is not a motion
measurement.

## Rules

- **Name a test after the requirement or the safety invariant it proves.** A
  test named after a function tests a function.
- **Fixed seeds.** A stochastic test or scenario keeps its seed and its
  parameters, and rerunning it reproduces the same result.
- **Simulator time, not the wall clock.** A scenario that reads the wall clock
  cannot be reproduced.
- **A refusal is tested as a refusal.** Every safety check has a test that
  supplies the input it must refuse and asserts the reason code.
- **A failure path is tested, not just the success path.** Publishing a feature
  without its failure test leaves its behaviour half specified.
- **Hot loops are computing code.** A per-step, per-tick, per-frame, or
  per-scene-object loop applies
  [the array rule](ADR.md#09-numerical-work-runs-on-numpy-arrays): cross into
  contiguous arrays once, and keep Pydantic, formatted logging, file input, and
  frame encoding outside the loop.
- **Safety does not depend on the simulator.** A safety check may read an
  estimate; it may not read exact simulated geometry just because the simulator
  offers it.
- **The measured part stays separate from the modelled part.** A capability run
  names its prediction origin; an oracle-truth result cannot satisfy a
  model-backed requirement.
- **Nothing expensive is hidden in setup.** A tier reports its setup, run, and
  teardown time; a scene build that dominates a tier is measured separately.

## Timeouts

A general pytest phase has 30 seconds. The environment-generation tier has the
same per-phase limit with four workers. A policy qualification run sets its own
limit and reports it with the result. A timeout is failure containment, not an
accepted duration: ordinary unit tests finish in milliseconds and integration
tests in seconds.

## Data adequacy

A test of a policy, a model-backed prediction, or an estimator needs a
data-adequacy audit of the exact data it consumes: revisions, coordinate frames,
calibration, timing, identity, labels, visibility, continuity, alignment,
leakage, and whether the downstream claim can be derived at all. A failing audit
stops the test and routes the repair to the earliest owner of the data. The
audit is [the data-adequacy audit](../glossary.md#data-adequacy-audit) of the
glossary.

## What is not tested here

Weight quality. A model-backed capability is judged by an evaluation run with
declared thresholds, error slices, a fixed baseline, and an oracle-truth bound.
Its test lists the run and the path of what it produced; it does not assert a
number the run is meant to discover.
