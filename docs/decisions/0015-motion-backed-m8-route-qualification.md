# 0015: Require Motion-Backed M8 Route Qualification

Status: Proposed
Date: 2026-07-21
Owner: Maksym Riabov
Related requirements: `ENV-012`, `MOB-008`, `MOB-014`, `MOB-015`
Related architecture: [Simulation architecture](../software/simulation/architecture.md), [robot runtime architecture](../software/robot-runtime/architecture.md)
Related pull requests: `feature/m8-runtime-qualification`

## Context

The ENV-012 executor previously proved that a residential scene could build,
reset the articulated robot and advance Genesis by one uncommanded step. That
did not exercise an authored O5/O6 route, window approaches or safe retreat and
therefore could not reveal route-clearance, wheel-support, mobility-hold or
closed-loop controller failures. The first motion-backed development prefix did
reveal two such failures: parked mast joints drifted beyond the drive tolerance,
and v5 route planning reserved only half-width clearance at points where the
controller can change heading. A subsequent physical prefix exposed a third:
the 2D planner labeled a high-grade frontage executable even though the scene's
own vertical-access truth required steps and Genesis measured chassis contact
at that transition.

Some authored scenes deliberately contain no executable route. Those scenes
must remain in the denominator as explicit blocked outcomes rather than being
dropped, relabelled or forced to claim motion.

## Decision Drivers

- Exercise the same deterministic runtime authority that owns application motion.
- Preserve fail-closed mast, boundary, contact and command behavior.
- Bind measured motion to the exact neutral scene and authored route truth.
- Retain blocked scenes honestly without treating an uncommanded step as motion.
- Repair clearance failures at the scene-planning owner rather than weakening
  runtime arrival or collision criteria.

## Considered Options

### Option 1: Reset And One-Step Evidence

Keep the existing rigid reset and single Genesis step. This is inexpensive and
useful as a lifecycle smoke, but it proves none of the route behavior required
by O5/O6 or ENV-012.

### Option 2: Geometric Route Preflight Only

Treat simulator-neutral route validity and clearance calculations as final
qualification. This keeps execution cheap but cannot detect controller drift,
wheel contact, actual chassis motion or a mismatch between the planned and
represented robot envelope.

### Option 3: Runtime-Authorized Genesis Route Execution

Reset every route independently, execute each authored executable route through
runtime autonomy authority, retain measured waypoint, support, contact and safe
retreat evidence, and record authored blocked routes as non-motion outcomes.
Measured mobility-hold drift remains a command rejection. Recovery enters
`CONTROLLED_RECOVERY`, commands the canonical parked pose, verifies convergence
and only then re-enters `MOBILITY` through valid workflow transitions.

## Decision

Select Option 3 for M8 and later qualification. Route planning reserves the
same conservative chassis envelope radius used by reset qualification at
heading-change points; straight passage width remains an independent geometric
constraint. Access revision v8 also consumes the compiler's frontage-grade
truth: a frontage above three degrees uses modeled steps or stairs, so its
front and rear routes from the frontage spawn are retained as explicit
`GRADE_BLOCKED` non-motion outcomes
instead of being upgraded by a clear 2D centerline. This threshold follows the
existing terrain transition contract; it is not inferred from a qualification
failure or relaxed to improve a pass rate. When the next authorized leg is more
than 135 degrees behind the
measured chassis heading, the M8 controller reverses that segment instead of
forcing a large in-place skid-steer turn; the segment and target remain subject
to the same deterministic authorization. For bounded heading error it uses the
accepted curved skid-steer capability to counter lateral drift while moving;
large errors still stop translation before rotation. The corpus runtime contract
accepts
either complete safe retreat
for an executable route or an explicit blocked non-motion outcome that exactly
matches authored truth. It rejects missing motion, incomplete approaches,
missing wheel support, unintended chassis contact, incomplete retreat and any
one-step substitute.

Access revision v8 uses native-heightfield-only qualification when selecting an
ENV-012 neutral default spawn. Corpus materialization must preserve its XY location,
route truth, approaches and safe pose, then refines only reset Z, attitude,
support gaps and stability evidence against the realized Genesis heightfield.
Both source and materialized task-oracle digests are retained. Generated
hardscape may support a standalone visual review helper, but it cannot place the
rigid robot for LOAD-1 because terrain-bound surfaces are aliases rather than
duplicate runtime colliders.

## Consequences

### Positive

- ENV-012 now exercises real wheel commands, controller state and safety gates.
- Physical failures route to the earliest controller, robot or scene owner.
- Blocked scenes remain honest denominator members.
- Mobility recovery is bounded, measured and state-machine-valid.

### Negative Or Cost

- Corpus execution is materially more expensive than a single step.
- Route timing is no longer comparable with the old `maximum_step_s` meaning and
  requires a separately measured performance-budget decision before freezing.
- Generator and route revisions change when corrected clearance invalidates an
  earlier overclaimed route.
- Frontage scenes remain valuable grade-coverage members even when their honest
  robot-route outcome is blocked; no manual stair traversal is implied.

### Follow-Up Work

- Benchmark executable-route wall time and revise the checked-in budget contract
  without reusing the old one-step threshold.
- Complete current-revision executable, narrow, reverse and blocked Genesis
  prefixes before freezing ENV-012.
- Add dynamic-site mutation, evidence invalidation and bounded replanning to the
  same runtime qualification path.

## Validation And Revisit Trigger

Validation requires a current-revision Genesis portfolio containing executable
front/rear routes and blocked routes, with complete route evidence and no
unintended contact. Revisit the envelope or controller contract if that
portfolio shows a repeatable mismatch between the conservative planned envelope
and measured collision-free chassis motion; do not revisit it merely to improve
the pass rate of a sealed suite.
