# 0015: Keep Motion-Backed Route Qualification Outside M8

Status: Accepted
Date: 2026-07-22
Owner: Maksym Riabov
Related requirements: `ENV-012`, `MOB-008`, `MOB-014`, `MOB-015`
Related architecture: [Simulation architecture](../software/simulation/architecture.md), [robot runtime architecture](../software/robot-runtime/architecture.md)
Related pull requests: `feature/m8-runtime-qualification`

## Context

M8 owns the generated residential environments. Its product-facing evidence is
that the complete authored scene is coherent, inspectable and executable by
Genesis: it compiles, materializes, resets, advances by a bounded simulation
step and renders. The authored access, approach, retreat and dynamic-event
contracts remain useful task truth for later policy work.

Executing every route with the represented robot tests the mobility controller,
contact handling and replanning stack rather than the authored environment. It
also makes environment acceptance depend on a substantially more expensive
qualification owned by later milestones. `ENV-012` does not require that route
replay.

## Decision

M8 does not execute authored routes, safe retreats or dynamic replans as part of
its acceptance gate.

- M8 retains and statically validates route, spawn, approach, retreat and
  dynamic-event task truth.
- M8 Genesis evidence binds the exact materialized scene identity, validates a
  single native terrain without duplicate ground support, resets the robot,
  advances at least one bounded simulation step and renders the scene.
- Deterministic runtime safety remains unchanged. If a later motion
  diagnostic is run, contact and authorization failures still fail closed.

The existing route-replay implementation is retained as dormant, optional
diagnostic code in case a future environment problem specifically requires it.
M8 does not invoke or validate that diagnostic, and its absence or failure
cannot reject an M8 environment.

## Consequences

M8 acceptance stays focused on the product artifact it owns and avoids spending
CPU on repeated controller qualification. M8 evidence cannot be used to claim
robot mobility, collision-free route execution, autonomous replanning or policy
qualification.

## Validation

The M8 executor must succeed without a route executor and must record one or
more advancing Genesis steps. Static task-truth validation continues to reject
missing, stale or inconsistent semantic references.
