# Agent Task: Complete M8 O5 And O6 Residential Access Geometry

Status: Implementation complete; independent acceptance pending
Owner: Codex
Branch: `feature/m8-o5-o6-completion`
Base: `feature/m8-o4-operable-windows` (reconcile onto the merged O4 result)

## Outcome

Generated residential sites contain coherent, inspectable front, side, and rear
access assemblies instead of the existing single-box placeholders. The neutral
manifest carries a complete, robot-revision-bound spawn and access-route
contract, including deterministic default selection and stable failure/recovery
outcomes.

## Source Requirements

- Product requirement:
  [PRD environment diversity](../../product/prd.md#p0-environment-and-site-diversity)
- Implementation milestone:
  [M8 O5 and O6](m8-implementation-tracker.md#o5--front-garden-and-access-objects)
- Owning architecture:
  [Simulation architecture section 5.1](../../software/simulation/architecture.md#51-p0-procedural-residential-environment-generation)
- Related decisions: existing P1-P4 geometry, OpenUSD, and Genesis review
  contracts

## Dependencies

- Accepted O1 and O2.
- O3 implementation and the final merged O4 result.
- Merge order: O3, O4, this O5/O6 completion branch.

## In Scope

- Visible O5 lawns, beds/edging, hardscape, boundaries, gates, steps/landings,
  railings, retaining and lightwell assemblies.
- Visible O6 side/rear passage, patio/deck, outbuilding, pergola, raised-bed,
  clothesline, storage/compost, utility, water-source and water-exclusion
  assemblies.
- Seeded physical variants, ownership/support evidence, access outcomes,
  qualified spawn/default contracts, route/retreat contracts, validation, tests,
  and actual Genesis visual-review artifacts.

## Out Of Scope

- O7 vegetation detail, O8 movable clutter/vehicles, O9 neighbourhood
  completion.
- Physical robot or hose simulation, production cleaning quality, and policy
  qualification. Visual review does not substitute for collision/contact
  evidence.

## Contracts And Invariants

- Geometry remains simulator-neutral; Genesis imports stay below the adapter
  boundary.
- Every O5/O6 object has a stable semantic ID and owning/supporting region or
  attachment.
- Spawn records use site-frame metres and normalized XYZW quaternions, bind the
  exact robot revision and complete zero-motion initial actuator state, and fail
  closed.
- The deterministic default is selected only from qualified candidates.
- Routes start at a qualified spawn, remain in the customer stay region,
  preserve the declared chassis clearance, reach two O3/O4 approaches where
  supported, and include retreat/safe-completion truth. Narrow or blocked rear
  cases declare stable outcomes.
- Water features are protected no-go geometry/regions; taps and hose-source
  anchors are task truth, not evidence of a connected or flowing hose.

## Acceptance Scenarios

### Scenario: Nominal front access

- Given a flat or supported residential frontage with an O3/O4 facade,
- When the neutral scene is compiled,
- Then at least one stable, robot-bound spawn is qualified, one deterministic
  default is named, and a valid route connects it to two approach poses and a
  safe retreat.

### Scenario: Narrow or blocked rear access

- Given a seeded side passage with insufficient turn or traversal clearance,
- When O6 access truth is compiled,
- Then the route records `REVERSE_ONLY`, `NO_TURNAROUND`, or a stable blocked
  reason; it is never silently advertised as nominal executable access.

### Scenario: Invalid placement

- Given an object outside its owner, unsupported above its surface, or blocking
  a required route without declared intent,
- When the scene is validated,
- Then validation fails with structured placement, support, or clearance
  evidence.

## Model And Data Work

Not applicable. This is deterministic generated geometry and evaluator truth; it
does not claim model-backed perception, planning, or autonomy.

## Required Verification

```bash
just check
pytest -q tests/environment_generation/test_front_garden_access.py tests/environment_generation/test_backyard_access.py
pytest -q tests/environment_generation/test_front_garden_access_stage.py tests/environment_generation/test_backyard_access_stage.py
just check-genesis-lifecycle
```

Run the repository O5/O6 Genesis render commands added by this task and visually
inspect every canonical image at original detail. Run affected Genesis tests
when locally viable.

## Demonstration Or Evaluation Artifacts

Deterministic actual-Genesis overview, access, facade, side/rear, robot-height,
and overhead images plus manifests recording seed, revisions, camera, render
mode, runtime roles, timings, and the visual-only claim boundary.

## Documentation Impact

Update the M8 tracker only with implemented facts and reproducible artifact
locations. Do not mark O5/O6 accepted; acceptance remains an independent owner
review.

## Open Decisions And Escalation Points

- No product, safety, framework, or P0/P2 boundary change is authorized.
- If the final O4 merge changes pane/approach contracts incompatibly, reconcile
  this branch to that contract rather than preserving a local O4 interpretation.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
