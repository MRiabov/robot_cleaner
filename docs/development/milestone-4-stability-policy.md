# Agent Task: Milestone 4 Stability And Wind Safety

Status: Implemented
Owner: Maksym Riabov
Branch: `feature/p0-stability-policy`
Base: `origin/main`

## Outcome

The runtime has a deterministic, versioned feasibility evaluator that turns fresh mast, tank, slope, support-load, and wind inputs into an interpretable safety decision.

## Source Requirements

- Product requirement: [PRD, MVP safety requirements](../product/prd.md)
- Implementation milestone: [Milestone 4](../software/implementation-plan.md#milestone-4-stability-and-wind-safety)
- Owning architecture: [runtime stability system](../software/robot-runtime/architecture.md#12-stability-system) and [hardware stability model](../hardware/architecture.md#106-parameterized-stability-model-and-mass-budget)
- Related decision: [Decision 0002](../decisions/0002-stability-edge-moment-convention.md)

## In Scope

- Versioned JSON feasibility parameters and explicit `1.5 kg`, `5 kg`, and `8 kg` mast cases.
- Support-polygon edge moments, signed margin, and bounded reach/yaw/elevation outputs.
- Mean, ramp, step, repeated, and direction-reversal wind profiles.
- Fail-closed freshness, uncertainty, support-load, slope, and margin behavior.
- Fixed numerical and generated invariant tests plus an executable CLI snapshot.

## Out Of Scope

- Physical calibration, CAD-derived leg linkage, contact/load sensing hardware, CFD, and sim-to-real validation.

## Contracts And Invariants

- Inputs and outputs are immutable Pydantic boundary models in `domain/stability.py`.
- Ground-frame metres, newtons, radians, seconds, and newton-metres are explicit in field names.
- Every support load and wind observation must be current; future-dated or stale observations fail closed.
- The parameter revision is carried in every assessment.
- An estimated support polygon is P0 scenario geometry only and is not a physical-stability claim.

## Acceptance Scenarios

### Scenario: Current safe feasibility snapshot

- Given: all supports have measured load, slope and wind are within limits, and the signed margin exceeds its threshold.
- When: the evaluator receives the versioned parameter set.
- Then: it returns safe-now/safe-to-clean, bounded limits, and the parameter revision.

### Scenario: Missing evidence or adverse condition

- Given: stale wind/load, inadequate front-support load, excessive slope, or negative margin.
- When: the evaluator runs.
- Then: it fails closed with stable reason codes and zero allowed movement limits.

## Required Verification

```bash
just check
uv run --locked robot-cleaner stability-demo
```

## Documentation Impact

The runtime and simulation architecture documents describe the versioned feasibility boundary and explicitly defer drawing-backed physical leg linkage and calibration.
