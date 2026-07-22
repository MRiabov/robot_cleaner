# 0017: Benchmark O9 Context Tiers In Fresh Processes

Status: Proposed
Date: 2026-07-22
Owner: Maksym Riabov
Related requirements: `ENV-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: `feature/m8-runtime-qualification`

## Context

O9 requires measured evidence that visual-only external context is cheaper as
Genesis `KinematicEntity` content than as fixed collision-disabled rigid
content, without changing task-relevant behavior. The integrated-scene
benchmark measured build, reset, viewer and step costs, but it had no equivalent
all-rigid mode or fail-closed comparison contract. Sequential modes in one
process would also contaminate peak memory and kernel/cache measurements.
The configured Salad workers and the Codex desktop terminal are EGL-only and
have no X display, so a viewer-only benchmark cannot produce evidence there.

## Decision Drivers

- Compare the same scene, assets, solver settings, step count and runner.
- Preserve semantic identities and task-relevant robot outcomes.
- Prove tiered external context contributes zero rigid semantic entities.
- Measure build, reset, first render, ongoing render, step and memory costs.
- Keep each materialization mode in a fresh process.

## Considered Options

### Option 1: Infer Benefit From Entity Counts

Counts prove solver exclusion but not build, render, step or memory benefit.

### Option 2: Switch Modes Sequentially In One Process

This is easy to automate but reuses Genesis global state and makes memory and
kernel timing order-dependent.

### Option 3: Fresh-Process Equivalent Modes With A Separate Comparator

Run the existing integrated-scene benchmark once per mode, retain both raw
records, and compare them in a third simulator-neutral command.

## Decision

Select Option 3. The loader accepts an explicit benchmark-only `all-rigid`
context mode that maps every source `KINEMATIC_VISUAL` object to a fixed,
collision-disabled `RigidEntity`; accepted runtime defaults remain `tiered`.
Both modes retain identical appearance-group geometry batches so the comparison
isolates solver ownership instead of confounding it with entity batching. A
batch containing external context uses `RigidEntity` only in the counterfactual
mode; physical-site visual duplicates remain kinematic in both modes.

Each raw record binds configuration, semantic-ID set, complete reset/final
simulator-neutral observations and their digests, faults, external-context
solver counts, build/reset/first-frame/viewer/step timings and peak RSS.
Benchmark revision v3 also supports one real
offscreen RGB camera created before the sole scene build. On an EGL runner it
records forced-render latency and megapixel throughput without manufacturing a
viewer or changing the represented entities. External-context solver counts
exclude terrain-bound visual/material aliases because those intentionally map
to the one native rigid terrain and are not O9 context. The comparator rejects
mismatched configuration, semantic IDs, task outcomes, non-zero tiered external
rigid count, zero
all-rigid external rigid count, or absence of at least a five-percent measured
improvement in one declared cost/throughput metric. It never averages away a
failed mode. Task parity requires exact sequence/time, joint-limit, water,
capability/revision, elastic-validity and fault state. Instantaneous contact and
elastic samples are compared by their deterministic authorization classes:
chassis contact, any/all wheel support, complete stabilizer support and whether
each elastic safety limit is exceeded. It allows only bounded solver-order
noise: 5 mm chassis position, 0.01 rad orientation, 0.02 m/s linear velocity,
0.05 rad/s angular velocity, 0.001 joint position and 0.001 brush compression.
These limits match the stationary-reset authorization envelope or are tighter;
an observation digest mismatch remains visible in each raw record but is not
itself a task failure.

## Consequences

### Positive

- The comparison measures the actual integrated O1--O9 runtime path.
- Raw mode records remain independently inspectable.
- A render-equivalent but solver-incorrect rigid substitution cannot pass.

### Negative Or Cost

- Two fresh Genesis processes and asset materializations are required.
- The comparator proves stationary reset/no-op task parity; route and cleaning
  acceptance remain owned by their motion-backed qualification evidence.
- No acceptance claim exists until both modes run on the same configured host.

### Follow-Up Work

- Execute both headless-camera modes through `render-dispatch` on one Salad
  worker generation and retain the comparator artifact. Viewer-host evidence
  remains optional additional evidence on a runner with a real display.
- Revisit task tolerances only when a hardware/runtime safety envelope changes;
  do not widen them to accept one failed comparison.

## Validation And Revisit Trigger

Validation requires both current-revision raw benchmark records and an accepted
comparison on the same runner. Revisit the five-percent threshold only with
repeated measurements showing it is below host noise or excludes a materially
valuable solver-count reduction; do not lower it to make one failed run pass.
