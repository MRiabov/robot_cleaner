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
The all-rigid path cannot use kinematic visual batches.

Each raw record binds configuration, semantic-ID set, reset/final observation
digests, faults, external-context solver counts, build/reset/first-frame/viewer/
step timings and peak RSS. The comparator rejects mismatched configuration,
semantic IDs, task outcomes, non-zero tiered external rigid count, zero
all-rigid external rigid count, or absence of at least a five-percent measured
improvement in one declared cost/throughput metric. It never averages away a
failed mode.

## Consequences

### Positive

- The comparison measures the actual integrated O1--O9 runtime path.
- Raw mode records remain independently inspectable.
- A render-equivalent but solver-incorrect rigid substitution cannot pass.

### Negative Or Cost

- Two fresh Genesis processes and asset materializations are required.
- Exact task-outcome digest parity is intentionally strict and may expose
  solver-order effects requiring an explicit tolerance decision.
- No acceptance claim exists until both modes run on the same configured host.

### Follow-Up Work

- Execute both modes through `render-dispatch` after Salad worker configuration
  is restored and retain the comparator artifact.
- If exact observation parity fails only by bounded floating-point noise, record
  and approve task-relevant numeric tolerances before changing the comparator.

## Validation And Revisit Trigger

Validation requires both current-revision raw benchmark records and an accepted
comparison on the same runner. Revisit the five-percent threshold only with
repeated measurements showing it is below host noise or excludes a materially
valuable solver-count reduction; do not lower it to make one failed run pass.
