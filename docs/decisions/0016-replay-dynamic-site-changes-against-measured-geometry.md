# 0016: Replay Dynamic Site Changes Against Measured Geometry

Status: Proposed
Date: 2026-07-22
Owner: Maksym Riabov
Related requirements: `ENV-005`, `ENV-011`, `ENV-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md), [robot policy architecture](../software/robot-policy/architecture.md)
Related pull requests: `feature/m8-runtime-qualification`

## Context

M8 task truth previously named an object, trigger time, invalidation labels and
expected response, but did not define a mutation or target pose. It could not be
replayed in Genesis. Candidate selection also admitted fixed gate submembers
inside the static aggregate, so the claimed dynamic stratum did not identify an
independently movable runtime entity. No evidence proved that the old route was
invalid, that semantic identity survived, or that a different safe route was
computed.

The first implementation slice exercised loose-object interruption without
claiming model-backed change detection. Revision v2 extends that same measured
translation contract to customer vehicles and grounded windfall branches.
Revision v3 also retains every unchanged projected collider already compatible
with the accepted baseline route, preventing a detour from cutting through
unrelated scene geometry. Hinged gate/door assemblies remain open.

## Decision Drivers

- Use simulation time rather than wall-clock scheduling.
- Preserve the same semantic object and runtime entity across the mutation.
- Reject stale route evidence before any post-change motion.
- Replan against measured runtime geometry, not only authored dimensions.
- Author only solvable `REPLAN` cases and retain impossible cases honestly.

## Considered Options

### Option 1: Record Expected Responses Without Applying Changes

This preserves the old compact task schema but supplies no runtime behavior or
evidence and therefore cannot satisfy the dynamic-site requirement.

### Option 2: Teleport Any Static Or Dynamic Object And Trust The Old Route

This makes a visible change but may move a member of the shared static
aggregate, lose identity, or authorize motion with stale clearance evidence.

### Option 3: Author Solvable Movable-Object Mutations And Replan Measured AABBs

Select a non-protected `DYNAMIC_RIGID` movable object, place its target on one
authored executable route only when deterministic neutral planning proves an
alternate route, then replay the translation at its declared simulation time.
The qualification baseline resolves the retained runtime entity, measures its
post-mutation AABB, invalidates the original route digest and computes a distinct
route before motion resumes.

## Decision

Select Option 3 for the first M8 dynamic-runtime slice. Task truth revision v5
records the mutation kind, site-frame target position and exact invalidated
route IDs. Generator revision v14 authors an event only when the source object
is independently dynamic and an alternate chassis-envelope route exists.

The event family is explicit. Fixed-seed selection rotates through movable
object, vehicle and vegetation candidates, then falls through only when the
preferred family has no solvable placement. Customer vehicles are represented
as protected `DYNAMIC_RIGID` entities rather than static-aggregate members. One
grounded, independently dynamic windfall branch provides the vegetation case;
standing tree assemblies remain protected static structures. These objects are
not available for ordinary policy manipulation: the scenario represents an
external occupied-site change.

At runtime, the mutation scheduler waits until the declared simulation time,
moves the same semantic entity with zero velocity, preserves its current
vertical coordinate, measures its AABB, and replans using the conservative
reset-envelope clearance. The planner retains unchanged collider projections
that the baseline route already cleared. It does not retroactively add a
conservative projection intersecting an already accepted approach endpoint;
doing so would erase the established access contract, while admitting such an
object elsewhere in a new detour would be equally unsafe. Evidence binds the
original and replanned route
digests, measured AABB, trigger and observation times, semantic identity, stale
route rejection, invalidated evidence classes, and expected versus actual
response.

This is deterministic M8 scenario and baseline evidence. It is not learned
change detection and must not be passed to a later model as evaluator truth.

## Consequences

### Positive

- The solvable-dynamic stratum now has executable mutation semantics.
- Stale pre-change route evidence cannot authorize post-change motion.
- Runtime replanning reflects the represented object's measured footprint.
- Replanned paths cannot cross unrelated baseline-compatible scene colliders.
- Unsolvable or all-blocked scenes do not receive a false `REPLAN` label.

### Negative Or Cost

- Dynamic units add trigger-wait and replanning cost to qualification.
- Vehicle and windfall-branch meshes add individual rigid entities to the
  accepted runtime scene.
- Static aggregate members cannot be moved independently without a separate
  gate/door materialization decision.
- Conservative structural projections already intersected by an accepted
  approach endpoint remain a documented compatibility exception until the
  access contract and its geometry can be revised together.

### Follow-Up Work

- Add articulated or independently materialized gate/door events.
- Obtain current-revision Genesis replay evidence for all three translation
  families; neutral authoring alone is not runtime acceptance.
- Replace deterministic baseline association with the selected M9+ perception
  and world-belief update while keeping runtime safety authoritative.

## Validation And Revisit Trigger

Validation requires deterministic neutral replay, at least 100 solvable events
in the exact 1,000-scene synthesis population, and Genesis evidence showing the
declared trigger time, retained identity, changed route digest, measured AABB
and safe completion. Revisit the contract if a represented dynamic asset cannot
retain a stable semantic entity through reset and translation, or if measured
motion shows the conservative AABB route is insufficient.
