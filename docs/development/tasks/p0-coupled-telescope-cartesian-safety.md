# Agent Task: Couple Telescope Motion And Guard Measured Tool Motion

Status: In progress
Owner: Robotics
Branch: `feature/m3-coupled-telescope-safety`
Base: `origin/main`

## Outcome

The Genesis robot extends and retracts its four visible telescope stages from
one independently controlled coordinate, publishes the measured cleaning-tool
pose after elastic dynamics, and rejects mounted-cleaning approach when
uncertainty-inflated robot geometry can contact the facade, window frame,
vegetation, or another obstacle before valid brush-on-glass contact.

## Source Requirements

- Product requirements: `ARM-013`, `AUT-004`, `ROB-002`, `ROB-004`, `SAF-004`,
  `PHY-009` in the [PRD](../../product/prd.md).
- Implementation milestone: M3 R3/R5E/R6 and M5 in the
  [software implementation plan](../../software/implementation-plan.md).
- Owning architecture: [simulation](../../software/simulation/architecture.md),
  [runtime](../../software/robot-runtime/architecture.md), and
  [policy](../../software/robot-policy/architecture.md).
- Related decisions: [Decision 0009](../../decisions/0009-genesis-elastic-mast-representation.md),
  [Decision 0011](../../decisions/0011-deterministic-mounted-cleaning-execution.md),
  and [Decision 0012](../../decisions/0012-coupled-telescope-and-measured-tool-pose.md).

## Dependencies

- M3 R1-R5E geometry, articulation, elastic-mast, and compliant-brush work on
  `origin/main`.
- The M5 top-first measured-coverage branch must rebase onto this branch after
  M3 coupling and feedback land. Its provisional four-stage gain/force tuning
  is not accepted evidence and must not be carried forward.

## In Scope

- One controlled telescope leader and three equal-travel constrained followers.
- Measurement and limit checking for all four physical stage coordinates.
- Simulator-neutral measured cleaning-tool pose with frame, simulation time,
  validity, uncertainty, velocity, and structured faults.
- Wind/load integration sufficient to displace the elastic mast and measured
  tool pose without wall-clock behavior.
- Conservative mounted-work swept-volume queries covering mast stages, head,
  brush, and declared hose allowance against facade and obstacle geometry.
- Water-off guarded approach, bounded Cartesian correction, unexpected-contact
  rejection, and deterministic halt/retreat semantics in M5 integration.
- Focused remote Genesis tests, performance metrics, and review renders using
  actual M8 facade/window geometry.

## Out Of Scope

- Selection or calibration of the physical pneumatic/cable telescope drive.
- Physical actuator sizing, firmware, motor drivers, or sensor integration.
- Product-grade wind limits or real-world flexible-body validation.
- Learned perception or localization; P0 tests use versioned bounded errors.
- Detailed hose dynamics, tree deformation, or cleaning-quality simulation.
- Treating a visual render as collision, dynamics, or safety qualification.

## Contracts And Invariants

- Semantic extension is metres in `[0, 5]`; each equal-travel stage is metres
  in `[0, 1.25]`; observed semantic extension is their sum.
- Only the leader DOF receives controller gains, force range, or target commands.
  Followers move through Genesis equality constraints. All stages remain
  measured, finite, and independently limit-checked.
- The v9 leader retains the `200 N` simulation force ceiling, `1 mm` semantic
  upper target inset, and `10 mm` semantic terminal tolerance. Its `80 kN/m`
  position gain is the minimum rounded correction derived from a converged
  `142.3 N` load, `1.90 mm` leader residual, and the additional `0.11 mm` per
  stage needed to put every follower inside its `2.5 mm` component band. The
  extension settling bound is `10.5 s`: the prior `10.0 s` sample was still
  moving at `0.49 mm/s`, while the additional half-second exposed the static
  residual rather than masking it with more timeout. A rejected `150 kN/m`
  trial saturated at `200 N` and oscillated at `0.59 m/s`; it is retained in
  dispatch evidence, not accepted as tuning. Position gain is controller
  stiffness, not a physical actuator rating. Revisit it with a selected
  actuator/transmission model.
- Both stabilizers are measured against their individual `5 mm` terminal bands
  before mast movement and are re-settled/rechecked after yaw, elevation, and
  extension establish the final support load. This closes the observed case in
  which the left foot drifted to `0.27958 m` after an initially valid `0.285 m`
  deployment. The loaded recheck then measured `25.46 N` at `5.092 mm` error;
  the stabilizer position gain is therefore `5.15 kN/m`, 3% above the derived
  `5.092 kN/m` lower bound. The `300 N` per-foot ceiling, `0.285 m` target, and
  `5 mm` tolerance remain unchanged.
- Semantic `elevation_rad` is mast tilt from the vertical home axis (`0` upright,
  `pi/2` horizontal), matching the Genesis joint. Stability and wind transforms
  may not reinterpret it as elevation above the ground plane.
- Reset may place complete fixture state before stepping. No accepted motion,
  stop, halt, timeout, or recovery path directly assigns follower position.
- Tool pose is expressed in the declared simulation/world frame after the
  current Genesis step. It includes simulation time and must be finite, fresh,
  valid, and consistent with the articulated cleaning-head link.
- Tool position uncertainty conservatively combines observation/calibration,
  base pose, target geometry, elastic state, and disturbance contributions.
  Unknown correlation may not be cancelled by root-sum-square aggregation.
- The analytic IK result is a proposal. Joint convergence alone never proves
  brush alignment or authorizes water.
- Clearance uses the complete motion swept envelope plus uncertainty and a
  configured safety margin. Collision callbacks are failure evidence, not the
  primary authorization mechanism.
- Approach begins at a collision-free normal backoff with water off. Motion uses
  bounded increments and continuously revalidates tool pose, elastic state,
  wind/load, contact, stability, and clearance.
- Glass contact is acceptable only on the selected pane inside its dilated-safe
  cleaning region. Early contact, wall/frame/vegetation contact, or ambiguous
  contact halts motion, disables water, and retreats or pauses with a stable
  reason code.
- Genesis owns simulation time. Policy and scenario logic do not depend on wall
  clock progression and do not import Genesis.

## Acceptance Scenarios

### Scenario: coupled extension and retraction

- Given the complete elastic Genesis robot at reset,
- When the runtime commands semantic extension out and back,
- Then exactly one telescope DOF is controller-driven, all four stages progress
  monotonically through the constraint, semantic extension reaches tolerance,
  and retraction completes without teleportation or follower commands.

### Scenario: flexible measured pose closes nominal IK

- Given a nominal window tool target and a valid lateral wind/hose load,
- When nominal IK drives yaw, elevation, and extension,
- Then the observed tool pose includes the elastic displacement, bounded
  Cartesian correction uses that measured pose, and joint-target convergence
  alone cannot complete alignment.

### Scenario: target estimate is beside the window

- Given a target or base-pose estimate whose bounded error overlaps adjacent
  wall or frame geometry,
- When mounted cleaning is requested,
- Then swept-clearance authorization fails before contact, water remains off,
  and a structured unsafe-clearance/uncertain-pose outcome is recorded.

### Scenario: tree intersects the approach envelope

- Given collision-relevant vegetation between the safe backoff and pane,
- When a nominal joint path would sweep the mast, head, brush, or hose allowance
  through that geometry,
- Then the approach is rejected or replanned; the tree is not downgraded to a
  visual-only entity to obtain a pass.

### Scenario: gust invalidates an active pass

- Given an active cleaning pass with initially valid clearance and stability,
- When a simulated gust makes wind evidence unsafe or moves the measured tool
  outside its tracking/deflection envelope,
- Then further approach and water stop, the controller enters its bounded
  retreat/pause response, and the pane is not marked complete.

## Model And Data Work

Not applicable. This task implements deterministic mechanism, feedback, and
safety contracts. Scenario truth is an oracle used for integration tests, not a
claim of learned perception or localization.

## Required Verification

All commands run through the remote development dispatcher:

```bash
just development-dispatch 'uv run --locked pytest -q <focused-tests>' remote
just development-dispatch 'just check' remote
```

Additional verification:

- Static lifecycle and general/Genesis boundary gates.
- Focused robot-description, articulation, runtime mechanism, elastic mast,
  measured tool-pose, swept-clearance, and M5 guarded-approach tests.
- Record one-scene setup/build duration, total duration, and peak RSS when the
  constrained articulation changes Genesis materialization.

## Demonstration Or Evaluation Artifacts

A fixed-seed remote renderer uses an accepted M8 house/facade and exact window
geometry. It records wide and tool-detail views, measured/target pose overlays,
obstacle and uncertainty-inflated swept volumes, wind/load revision, controller
revision, robot/environment digests, hashes, performance, and explicit
acceptance state. A failed scenario remains labelled not acceptable and is not
replaced or omitted.

## Documentation Impact

- Amend the M3 tracker and simulation architecture for coupled actuation and
  measured tool-pose ownership.
- Amend runtime/policy architecture and M5 documentation for predictive
  clearance, uncertainty, guarded approach, and failure semantics.
- Do not resolve the PRD's open physical telescope-transmission question.

## Open Decisions And Escalation Points

- Physical telescope drive and stage sequencing remain a hardware decision.
- Product wind envelope and sensor uncertainty require measured P2 evidence.
- If Genesis mimic constraints cannot remain stable with the elastic descendant
  and compliant contact in the lifecycle budget, collect solver evidence before
  proposing a different coupling representation.

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes remotely.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
