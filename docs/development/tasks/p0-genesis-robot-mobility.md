# Agent Task: Genesis Robot Mobility And Articulation Remediation

Status: Reopened; prior M3 acceptance invalidated; not accepted
Owner: Maksym Riabov
Branch: `feature/genesis-mobility-validation`
Base: `origin/main`
Remediation ID: `M3-R1`

## Outcome

The instantiated Genesis robot moves its chassis forward and in reverse, turns
left and right, stops, and moves mast yaw, elevation, and extension through
simulated time in response to bounded runtime commands. The resulting body and
joint motion is measured from Genesis state, remains stable and collision-aware,
and is reproducible from a fixed seed.

This is the single remediation milestone for robot movement. It reopens
[Milestone 3](../../software/implementation-plan.md#milestone-3-robot-simulation-foundation)
and supplies the physical-execution prerequisite missing from M5 and M7. It does
not create a new product milestone number or distribute drivetrain and mast
qualification across later policy milestones.

## Why The Previous Gate Is Invalid

The 2026-07-13 audit found that the current Genesis adapter proves command
dispatch, time advancement, reset determinism, joint-limit rejection, and mast
joint endpoints, but not qualified robot movement:

- chassis commands write planar velocity directly to the free-base degrees of
  freedom and step once;
- all four wheel links are fixed, visual-only links without collision geometry,
  rotational joints, or a traction-producing controller;
- a representative `0.1 m/s`, `0.2 rad/s`, `1 s` command produced only about
  `0.016 m` translation and `0.014 rad` yaw while the chassis dropped about
  `0.033 m` and pitched about `0.24 rad`;
- mast commands directly assign joint positions and then step once, so endpoint
  observations do not prove time-progressive bounded actuator motion; and
- the M7 scenario changes abstract fake-environment localization instead of
  moving the Genesis robot between approach poses.

Those results are diagnostic evidence, not acceptance tolerances. The
implementation must declare tolerances before producing replacement evidence.

## Source Requirements

- Product requirements: [MOB-008, MOB-014, MOB-015, and MOB-017](../../product/prd.md#111-mobility), [ARM-010 and ARM-012](../../product/prd.md#112-arm-and-reach), and [AUT-003, AUT-008, and AUT-010](../../product/prd.md#116-ai-perception-and-autonomy).
- Implementation milestone: [Milestone 3](../../software/implementation-plan.md#milestone-3-robot-simulation-foundation).
- Owning architecture: [P0 Genesis motion qualification](../../software/simulation/architecture.md#11-p0-genesis-motion-qualification) and [runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Runtime invariants: [physical motion modes](../../software/robot-runtime/architecture.md#71-physical-motion-modes).
- Hardware constraints: [wheeled chassis](../../hardware/architecture.md#41-baseline-choice-wheeled-rather-than-tracked) and [mast axes](../../hardware/architecture.md#51-axes-of-motion).
- Existing robot-description decision: [Decision 0001](../../decisions/0001-genesis-robot-description-format.md).

## Dependencies

- M1 supplies typed bounded drive/mast commands, results, faults, and simulation
  time semantics.
- M2 supplies drive/mast mutual exclusion, stop/E-stop, watchdog, freshness, and
  physical-mode authorization.
- The pinned Genesis version, URDF boundary, headless CI path, and stable
  semantic identifiers from the original M3 implementation remain reusable.
- The selected turning and actuation abstraction must be recorded before the
  drivetrain implementation is accepted. It must remain compatible with the
  hardware architecture's wheeled chassis without claiming unmeasured physical
  drivetrain fidelity.

## In Scope

- A versioned Genesis mobility model with collision-bearing ground-contact
  geometry and an explicit bounded command-to-chassis-motion path.
- The steering/turning abstraction required for forward, reverse, left-turn,
  right-turn, and stop behavior.
- Time-progressive mast yaw, elevation, and extension control with configured
  position, velocity, acceleration where represented, effort, and stop limits.
- Measured chassis pose, velocity, roll/pitch/yaw, vertical drift, joint state,
  wheel/support contact, collision, command-result, and fault observations.
- Fixed-seed flat-ground, turn, stop, combined-motion, terrain-contact,
  obstruction, mast-axis, limit, mode-interlock, pause, and E-stop scenarios.
- A machine-readable trace and summary that compare commanded and observed
  motion against preregistered tolerances.
- Re-execution of the M5 Genesis single-pane and M7 two-approach-pose scenarios
  after the motion gate passes.

## Out Of Scope

- Physical motor selection, firmware, motor-current control, encoders,
  drivetrain manufacture, Raspberry Pi packaging, or board transports.
- Calibrated real-world tyre friction, slip, suspension, backlash, actuator
  response, mast compliance, system identification, or sim-to-real validation.
- Production CAD parity or claims that Genesis success proves physical mobility
  or physical cleaning quality.
- Autonomous route planning, perception, model training, or learned action
  selection beyond the deterministic scenarios needed to qualify execution.

## Contracts And Invariants

- Genesis owns reset, stepping, contact integration, and simulation time. No
  qualification scenario advances robot state by wall-clock time.
- Policy and runtime modules remain Genesis-independent and use stable semantic
  actuator, sensor, frame, result, and fault identifiers.
- Qualifying chassis displacement and heading come from the instantiated
  Genesis robot body. Updating localization, task progress, or a fake pose does
  not count as motion.
- A free-base pose/velocity write may be retained only as a clearly named test
  fixture or explicitly decision-backed constrained model. It cannot by itself
  satisfy wheel-ground, terrain, collision, stopping, or navigation evidence.
- The selected P0 drivetrain must make its ground-contact and turning model
  explicit. Any wheel/traction claim requires collision-bearing wheel geometry,
  commanded actuation, and observed contact/slip evidence.
- Mast axes progress over more than one simulation step under bounded control.
  Direct joint-position assignment may reset fixtures but cannot satisfy
  commanded actuator-motion acceptance.
- Chassis driving and mast operation remain mutually exclusive. Pause, stop,
  watchdog expiry, fault, and E-stop produce the existing deterministic safe
  outcomes.
- Scenario tolerances, seed, timestep/substeps, robot-description revision,
  controller revision, terrain/contact parameters, and initial state are frozen
  before qualification results are inspected.

## Milestone Steps

All five steps belong to `M3-R1` and close one acceptance gate.

1. **`M3-R1.1` — Baseline and motion-model decision.** Preserve the failing
   baseline trace, select and document the wheeled drive/turning abstraction and
   mast control abstraction, define frames/signs/units, and preregister numeric
   tolerances and fixed scenarios.
2. **`M3-R1.2` — Chassis mobility.** Add the required collision/contact model,
   drive and steering/turning actuation, bounded controller, semantic bindings,
   and observations for forward, reverse, left/right turn, and stop.
3. **`M3-R1.3` — Mast articulation.** Replace acceptance dependence on direct
   joint teleport with bounded time-progressive yaw/elevation/extension motion,
   limit handling, stop behavior, and motion/result telemetry.
4. **`M3-R1.4` — Qualification scenarios and artifact.** Run fixed-seed
   displacement, heading, attitude, contact, collision, mast, interlock, and
   fault scenarios; emit a trace and pass/fail summary; cover successful and
   meaningful failure paths in Genesis tests.
5. **`M3-R1.5` — Downstream reacceptance.** Run the M5 single-pane and M7
   two-window navigation scenarios using actual Genesis motion. Update their
   task status only from the new evidence; do not reuse fake-localization or
   direct-joint-endpoint evidence as final acceptance.

## Acceptance Scenarios

### Scenario: Sustained forward and reverse drive

- Given: a fixed-seed flat collision-bearing surface, the qualified initial
  robot state, and `MOBILITY` mode.
- When: equal-duration bounded forward, stop, and reverse commands execute.
- Then: Genesis body displacement has the commanded sign and preregistered
  magnitude tolerance, the stop settles within the residual speed/distance
  bounds, height and roll/pitch remain bounded, required ground contacts remain
  valid, and replay stays within deterministic tolerances.

### Scenario: Left and right chassis turning

- Given: the same robot and declared drive/turning model.
- When: bounded left and right turn cases execute for preregistered durations.
- Then: measured Genesis body yaw has the commanded sign and magnitude tolerance,
  translation/slip matches the declared turn model, the chassis does not fall or
  penetrate terrain, and an abstract localization update is not used as evidence.

### Scenario: Time-progressive mast motion

- Given: a stationary chassis in authorized `MAST_OPERATION` with current
  support/stability inputs.
- When: bounded yaw, elevation, and extension targets execute independently and
  in an allowed coordinated sequence.
- Then: each Genesis joint progresses over multiple simulation steps, respects
  configured motion and position limits, reaches the target tolerance, stops,
  and reports a replayable measured trajectory.

### Scenario: Unsafe or obstructed motion

- Given: a prohibited physical mode, E-stop/watchdog/freshness failure, or a
  collision-bearing obstacle/terrain case.
- When: a drive or mast command is attempted.
- Then: deterministic authority rejects or halts it with a stable reason,
  persistent actuation ceases, no prohibited cross-mode motion occurs, and the
  trace records the physical and command outcome.

### Scenario: Genesis-backed downstream navigation

- Given: the fixed M7 two-window site and the accepted M3 robot/controller
  revisions.
- When: the navigation policy visits both approach poses and finishes at the
  safe in-region completion pose.
- Then: every pose transition reconciles to measured Genesis chassis motion and
  collision/contact state; direct mutation of fake localization cannot satisfy
  the scenario.

## Model And Data Work

Not applicable. This is deterministic simulator/runtime execution work. Fixed
scenario inputs and generated traces are verification artifacts, not ML data or
model-backed capability evidence.

## Required Verification

```bash
just check
PYOPENGL_PLATFORM=egl uv run --locked pytest tests/genesis -q
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner genesis-mobility-demo \
  --seed 41 --artifact-dir /tmp/genesis-mobility
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner genesis-single-pane-demo \
  --seed 17 --events-path /tmp/single-pane-events.jsonl
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner site-navigation-demo \
  --seed 23 --environment genesis --artifact-dir /tmp/site-navigation
just ci
```

The mobility command and Genesis navigation options that do not yet exist are
required deliverables, not claims about the current command surface.

## Demonstration Or Evaluation Artifacts

The mobility demonstration writes a versioned manifest, per-step command and
state trace, and summary containing:

- seed, timestep/substeps, Genesis/backend, robot-description, controller,
  terrain/contact, and scenario revisions;
- commanded and measured displacement, heading, velocity, stop distance,
  height, roll/pitch, joint trajectories, contact/collision state, and faults;
- preregistered tolerances plus pass/fail for every scenario; and
- links or digests for the rerun M5 and M7 artifacts.

## Documentation Impact

- The implementation plan owns the reopened M3 scope and downstream gate.
- The simulation architecture owns the P0 motion-fidelity boundary.
- The M5 and M7 task documents own their invalidated and later reaccepted
  status.
- The policy execution tracker records that M9-M22 Genesis execution cannot
  rely on the previously accepted M3/M7 movement evidence.

## Open Decisions And Escalation Points

- Record the P0 steering/turning and actuation abstraction before implementing
  it. Compare the smallest credible wheeled alternatives against Genesis
  contact stability, controllability, terrain needs, maintainability, and the
  hardware architecture. Do not infer a production drivetrain from the current
  four fixed visual wheels.
- If the selected abstraction cannot provide wheel-ground evidence, explicitly
  limit its claim and keep terrain/navigation qualification blocked rather than
  relabeling body motion as traction.
- A new major simulator/control framework, weakened safety invariant, physical
  firmware scope, or product operating-domain reduction requires owner
  direction.

## Completion Checklist

- [ ] Motion-model decision and preregistered tolerances are committed.
- [ ] Forward, reverse, left/right turn, and stop pass from measured Genesis
  body state.
- [ ] Mast yaw, elevation, and extension pass with time-progressive bounded
  trajectories.
- [ ] Contact, collision, attitude, mode-interlock, stop, and fault paths pass.
- [ ] M5 and M7 Genesis scenarios pass without direct pose/joint teleport as
  acceptance evidence.
- [ ] `just check` and `just ci` pass.
- [ ] Reproducible artifacts and exact validation commands are recorded.
- [ ] Canonical documents and downstream task statuses match the evidence.
- [ ] No P2 physical implementation or sim-to-real claim is included.
