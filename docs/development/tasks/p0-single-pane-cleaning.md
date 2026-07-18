# Agent Task: Autonomous Single-Pane Cleaning

Status: Deterministic policy implemented; final Genesis mast/brush execution acceptance suspended
Owner: Maksym Riabov
Branch: `feature/p0-single-pane-cleaning`
Base: `feature/p0-stability-policy` at `2252a13`; M5 consumes M4's committed gate

## Outcome

An autonomous policy can use exact scenario geometry to align to, clean, and
retract from one rectangular pane with a deterministic vertical coverage plan.
It produces a replayable path result, keeps water enabled only for active
cleaning, and reaches a defined safe outcome for pause, abort, E-stop, and
injected cleaning faults.

## Source Requirements

- Product requirement: [Story 5: Autonomous Pane Cleaning](../../product/prd.md#story-5-autonomous-pane-cleaning), [Story 6: Water Supply Flexibility](../../product/prd.md#story-6-water-supply-flexibility), and [P0 safety requirements](../../product/prd.md#112-safety-and-stability).
- Implementation milestone: [Milestone 5](../../software/implementation-plan.md#milestone-5-autonomous-pane-cleaning).
- Owning architecture: [runtime state and mode separation](../../software/robot-runtime/architecture.md#31-state-model), [runtime authority](../../software/robot-runtime/architecture.md#34-command-and-safety-authority), [alignment](../../software/implementation-plan.md#63-alignment), [cleaning](../../software/implementation-plan.md#64-cleaning), and [simulation runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Related decisions: [Decision 0001](../../decisions/0001-genesis-robot-description-format.md).

## Dependencies

- M2 runtime command authority and water interlocks are present on `origin/main`.
- M3 simulator-neutral Genesis adapter is present on `origin/main`.
- Reopened [`M3-R1`](./p0-genesis-robot-mobility.md) must visually accept the
  complete robot, qualify direct time-progressive stabilizer/yaw/elevation/
  extension motion, qualify the low-resolution compliant brush, and bind those
  mechanisms through `R5` before this task can claim final Genesis execution.
- M4's authoritative stability-gate contract is available at `2252a13` and is this branch's direct base. Merge M4 before M5.

## In Scope

- Typed pane-local rectangular geometry, bounded mast target poses, and stable pane/frame identifiers.
- Oracle geometry, cleaning-start pose, retraction pose, and deterministic pane-local to mast-target mapping.
- Configurable vertical serpentine passes, overlap, optional closed edge/rinse path, boundary validation, and exact clipped-swath coverage calculation.
- A pane-cleaning state machine using simulator-neutral runtime commands and an injected M4 safety-gate protocol.
- Water, pause/resume/abort, contact-loss, over-threshold force-transient,
  low-water, actuator-limit, and E-stop behavior with structured events.
- Fixed-seed single-pane fake and Genesis scenario assets, executable demonstration, and deterministic tests.

## Out Of Scope

- Stability, wind, load, support-polygon, or uncertainty calculation. M4 owns all production safe-to-clean decisions.
- Production perception, pane inference, model providers, multi-pane sequencing, navigation, detailed cleaning-fluid/dirt physics, physical firmware, and HIL.
- Claims about real-world cleaning quality or sim-to-real validation.

## Contracts And Invariants

- Pane-local coordinates use metres with origin at the pane's lower-left corner; `+x` points right and `+y` points upward when viewing the exterior pane face.
- Oracle providers use stable pane/frame identifiers and bounded `MastTargetPose` values; they do not expose Genesis APIs or raw actuator effort.
- The planner records vertical coverage segments and an optional closed edge/rinse perimeter path. It fails validation when a path leaves the pane or coverage is below the configured threshold.
- Every mast movement and water-enable transition consumes M4's current `StabilityAssessment`; M5 does not derive stability from its own inputs.
- M4's missing, stale, future-dated, uncertain, denied, or out-of-envelope result fails closed: water is disabled and the workflow pauses before another cleaning command.
- Water may be enabled only while runtime workflow state is `CLEANING`, physical mode is `MAST_OPERATION`, the safety decision is current, and water state is available.
- Pause, abort, and E-stop immediately request the runtime safe halt, disabling water. Resume returns through an explicit runtime transition and reauthorizes before water may be enabled again.
- Contact loss and low water pause for intervention; an over-threshold force
  transient and an actuator limit enter runtime fault lockout. Every outcome is
  evented using simulation time.

## Acceptance Scenarios

### Scenario: Deterministic rectangular-pane completion

- Given: a fixed-seed oracle pane, current safety inputs, and an M4-compatible gate that authorizes the bounded target poses.
- When: the workflow stabilizes, aligns, enables water, executes its vertical passes and optional edge/rinse path, disables water, and retracts.
- Then: the runtime completes without routine human confirmation, all path points remain in the pane, coverage meets the configured threshold, water is off at completion, and the event stream is repeatable.
- And: the accepted Genesis run moves mast yaw, elevation, and extension through
  the bounded multi-step M3 controller and visibly compresses/releases the M3
  compliant brush in recorded `soft_contact` mode; direct joint endpoint
  assignment or a rigid/visual-only brush is not final cleaning-execution
  evidence.

### Scenario: Unsafe or stale cleaning authorization

- Given: the workflow is aligned or cleaning.
- When: M4 returns a denied, stale, future-dated, or out-of-envelope `safe_to_clean` decision.
- Then: no further mast command reaches the adapter, water is disabled, the workflow pauses, and its structured event names the supplied reason code.

### Scenario: Injected cleaning fault

- Given: water is enabled during a cleaning pass.
- When: the scenario injects contact loss, an over-threshold force transient,
  low water, actuator limit, pause, abort, or E-stop.
- Then: the specified pause, fault-lockout, manual-recovery, or E-stop outcome occurs; water is disabled; and the deterministic event stream identifies the fault and simulation timestamp.

## Required Verification

```bash
just check
```

Additional verification:

```bash
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner genesis-single-pane-demo --seed 17 --events-path /tmp/single-pane-events.jsonl
just render-dispatch render-m5-residential-cleaning \
  artifacts/milestone-5/residential-cleaning-review \
  '701 dublin-zero-setback-bay house.window.front.left.pane artifacts/milestone-5/residential-cleaning-review' \
  remote
```

The original Genesis scenario mounts the standalone static pane asset and calls
M4's real evaluator for every cleaning-stage authorization. Its repaired
adapter now uses bounded controller motion and the compliant brush, but the
standalone pane does not represent current M8 window geometry and produces no
reviewable video. The residential render command instead resolves an exact M8
pane and its window/facade context, records the full-physics runtime episode,
and retains a failed episode with `NOT_ACCEPTABLE` status rather than dropping
or relabelling it.

## Demonstration Or Evaluation Artifacts

The executable demonstration writes a JSONL event stream. The residential
review additionally writes an MP4 and manifest binding the M8 generator and
scene digest, pane semantic ID and exact geometry digest, robot/controller and
brush revisions, camera, video hash, and measured result. The first such run on
2026-07-18 fails at `0.033434 m` brush compression versus the `0.020 m`
maximum. This is evidence that M5 remains open, not a completed demonstration.
The inspected 44-frame exterior recording also shows that the current
`0.18 rad` yaw and `0.20 m` extension mapping keeps the head near the pane's
centre instead of visibly sweeping its full `0.81124 x 1.43 m` surface. The
planner's abstract clipped-swath result must not substitute for measured
physical head coverage.
[PR #172](https://github.com/MRiabov/robot_cleaner/pull/172) makes this evidence
boundary explicit for deterministic mounted cleaning. The current workflow
commands only each `cleaning_pass.end` before incrementing its completed-pass
counter, so it does not yet execute or measure the planned start-to-end stroke.

The dependent remediation replaces that behavior with deterministic Cartesian
stroke interpolation at a maximum `0.25 m` pane-local waypoint spacing. Runtime
`SUCCEEDED` feedback now includes the measured terminal mast pose; the workflow
faults on missing or mismatched feedback, counts a pass only after every
waypoint is confirmed, and recomputes measured executed coverage from confirmed
strokes. The exact M8 assembly is rigidly transformed as a whole to a declared
cleaning base with the target pane front at `x = 0.60 m` and centre at
`z = 2.50 m`. Its pane, frame, facade, and house-relative geometry are
unchanged, and the nominal brush contact depth remains derived from the
accepted R4 contact pose rather than from the M8 failure result.

## Documentation Impact

This task document records the M4 provider dependency and pane-local coordinate
contract. The implementation plan remains the milestone owner; its M4/M5
dependency note matches the implemented adapter.

## Open Decisions And Escalation Points

- M4 owns the final safety decision schema, reason-code enum, parameter revision, and conservative freshness/uncertainty semantics. This implementation must adapt rather than fork those choices.
- Exact Genesis pane mounting and inverse kinematic mapping must preserve the pane-local contract. Any new coordinate-frame convention requires the owning simulation/runtime documentation or a decision record.
- Detailed water flow, dirt removal, calibrated bristle/force behaviour, and
  real cleaning quality remain excluded from P0. M3-R1's coarse compliant
  contact is required only to represent visible brush compression, clearance,
  recovery, and contact execution at bounded compute cost.

## Completion Checklist

- [x] Deterministic policy outcome is implemented.
- [ ] Final Genesis stabilizer/yaw/elevation/extension motion and compliant
  brush contact are qualified through `M3-R1/R1`-`R5`, and the single-pane
  `R6` scenario is rerun in `soft_contact` mode.
- [x] Success and meaningful failure paths are tested.
- [ ] Final `just check` and `just ci` pass at the `M3-R1` reacceptance revision.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and reviewer focus.
