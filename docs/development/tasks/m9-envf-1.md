# Agent Task: M9 ENVF-1 Neutral Environment Factory

Status: In progress
Owner: Maksym Riabov
Branch: `feature/m9-envf-1`
Base: `origin/main`

## Outcome

M9 has an immutable, simulator-neutral factory request and lifecycle facade for
registered M8 scene manifests. A factory validates the full scene and revision
bundle before any backend is initialized, then exposes only reset, observation,
bounded-command dispatch, bounded step, termination, faults, and outcome state.

This batch intentionally does not create observation sensors, training truth,
evaluator truth, raw episode records, population splits, or dataset exports.
Those are `OBS-1`, `TRUTH-1`, `TRACE-1`, and `POP-1` respectively. The current
factory contract is also backend-agnostic. The current Genesis builder
materializes the available manifest terrain and semantic objects in the same
world as the M3 robot; final acceptance across all accepted M8 scenes remains
dependent on M8's integrated runtime world and recorded corpus.

## Source Requirements

- [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff).
- [`ENVF-1`](./robotic-policy-execution-tracker.md#m9-batches-policy-ready-simulation-and-data-handoff).
- [Simulation architecture](../../software/simulation/architecture.md).
- [M8 task and manifest contract](./p0-procedural-environments.md).

## Contracts And Invariants

- The request is frozen Pydantic data and names the M8 manifest plus generator,
  assets, renderer, terrain, backend, sensor rig, robot, and task revisions.
- The request seed and source generator/asset revisions must equal the immutable
  scene manifest values; a registered factory rejects unknown manifests and
  unsupported revision combinations with stable reason codes.
- The factory owns no Genesis import and exposes no Genesis type or index.
  A backend adapter alone owns materialization, reset, stepping, and cleanup.
- Simulation time remains backend-owned. `step` requires an explicit bounded
  count, and the facade performs no wall-clock work.
- Command dispatch accepts only the existing bounded semantic drive, mast, and
  water commands. It does not authorize them or decide task outcomes.
- Lifecycle outcome is deliberately distinct from task outcome. M9's evaluator
  oracle is deferred to `TRUTH-1` and therefore cannot appear in this API.

## Acceptance Scenarios

### Equivalent registered request

Given the same registered M8 scene and complete matching revision bundle, a
factory accepts the request. Reset, observation, bounded command dispatch, and
bounded stepping retain the same request/scene digests and revision bundle.

### Unknown or stale input

Given an unregistered scene or an incompatible revision bundle, the factory
rejects it before calling the backend builder and preserves structured reason
codes for the caller.

### Neutral termination

Given an active environment, termination stops motion and records only a
requested lifecycle terminal state. It never reports a cleaning/job result.

## Required Verification

```bash
just check
```

## Demonstration Or Evaluation Artifacts

Not applicable for this contract-only start. `TRACE-1` will own persistent raw
episode artifacts and replay.

## Documentation Impact

This task documents an implementation of the already-approved M9 contract; it
does not change product or architecture behavior.
