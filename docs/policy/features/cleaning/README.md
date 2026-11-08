# Cleaning

## What this is

The mounted cleaning executor. It takes one
[pane target](../../../glossary.md#pane-target), plans a rectangular
pane-coverage path over it, aligns the cleaning head, holds
[brush contact](../../../glossary.md#brush-contact) through each
[pass](../../../glossary.md#cleaning-pass), runs the water only while a pass is
active, and retracts.

The executor does not decide whether a window face can be cleaned. It receives a
`WindowFaceWorkability` result from
[the policy's window face workability predicate](../../architecture.md#the-workable-window-face-decision),
plans only a `WORKABLE` window face, and plans only that result's required
regions. A rule-named best-effort region is recorded, not invented.

Once the runtime accepts a pane target and enters `MAST_OPERATION`, this feature
owns the motion. It generates every mast reference, chooses the safe
interruption point, and decides when the pass is done. The force the brush may
apply is bounded by the runtime and the mechanism, never by a policy proposal. A
model-backed policy proposal may choose or refine the target, report an
obstruction or a contact loss, judge
[pane completion](../../../glossary.md#pane-completion), or request one more
bounded region; it never streams the cleaning motion
([cleaning ADR 01](ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)).

The plan is a serpentine of vertical passes clipped to the pane, with an
optional closed edge and rinse path. The frame is planned first, member by
member: every plastic member on the glass — top rail, bottom rail, stiles,
mullions, and transoms — is a required region, and a region the working position
cannot seat on refuses the face instead of leaving a glass-only pass
([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).
Pane coverage is calculated from
the clipped brush swaths, not from the commanded path, so a pass that leaves the
pane contributes nothing; a swath is the engaged width the tips actually touch,
credited only where the carrier is held over the pane inside the accepted gap
range
([ADR 03](ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)).
The approach itself is bounded by the carrier's clearance to the estimated pane
surface, not by a bristle reading: compression is not a measurable quantity on
this machine, and the engaged tufts locate the contact without ever stopping
the press, while credit comes from the carrier's pose and the gap it held
([ADR 06](ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
The lowest `0.25 m` is best-effort: the pass aims for
the sill, and a pose that cannot reach it still completes the pane
([CLN-009](../../../prd.md#cleaning)).

A [second pass](../../../glossary.md#second-pass) is requested per pane, never
per job. The bounded re-clean box in [CLN-008](../../../prd.md#cleaning) is
required behaviour and is not implemented yet: one box wholly inside the
cleanable pane, covering at most 25% of it, one active at a time, at most two
extra passes in a pane attempt. Its test is planned in [testing](testing.md).

Water follows the pass. It is enabled after alignment and the stability check,
it flows while the workflow is `CLEANING`, and it is disabled before retraction.
A pause, an abort, a contact loss, or an e-stop disables it immediately, and a
resume reauthorizes it before the next pass.

## Read next

- [requirements](requirements.md)
- [data-models](data-models.md)
- [ADR](ADR.md)
- [testing](testing.md)
- [Manual verification](manual-verification.md)
- [file-trees](file-trees.md)
- [policy architecture](../../architecture.md) for where a policy proposal stops
  and the executor starts

## Consumes

- The `WindowFaceWorkability` result from
  [the policy's window face workability predicate](../../architecture.md#the-workable-window-face-decision),
  with its working positions and its required and best-effort regions. The
  executor plans only a `WORKABLE` window face and never decides window face
  workability again.
- `StabilityAssessment` from
  `src/robot_cleaner/runtime/features/stability/models.py`, published by the
  runtime epic. Every mast movement and every water transition reads the current
  assessment; this feature never derives stability itself.
- `WorkflowState`, `PhysicalMode`, `MastPositionCommand`, `WaterSetCommand`, and
  the actuator-command results from
  `src/robot_cleaner/runtime/features/command_authorization/models/`, published
  by the runtime epic.
- `RuntimeController` from
  `src/robot_cleaner/runtime/features/command_authorization/controller.py`, as
  the interface that executes an actuator command and reports its result.
- `RuntimeSimulatorBackend` and `SimulationClock` from
  `src/robot_cleaner/runtime/features/control_loop/contract/`, and
  `SafetyInputs` from
  `src/robot_cleaner/runtime/features/control_loop/models/runtime_snapshot.py`,
  published by the runtime epic. The entry point that runs a case supplies the
  backend and the clock, and the case records the safety snapshot it installed.
- `PaneTargetProvider` from
  `src/robot_cleaner/policy/features/cleaning/oracle_reference.py`, which
  supplies the pane geometry and the bounded start and retraction poses.
- `BrushPoseEstimate` and `ChannelState` from
  `src/robot_cleaner/policy/features/cleaning/brush_pose/models.py` and
  `src/robot_cleaner/runtime/features/control_loop/models/policy_observation.py`,
  the optical pose channel this feature measures and spends. The channel's
  measurement arrangement is [hardware's](../../../hardware/brush-pose.md); the
  estimator, the channel state, and the fallback are this feature's.
- `PolygonPaneGeometry`, `GablePrismGeometry`, and `PaneSurfaceBoundary` from
  `src/robot_cleaner/simulation/scene/features/glazing/models.py`,
  `src/robot_cleaner/simulation/scene/features/house_structure/models.py`, and
  `src/robot_cleaner/simulation/scene/features/openings/surfaces.py`, and
  `SceneObject` from `src/robot_cleaner/simulation/scene/models.py`, published
  by the scene epic. The planner partitions the pane geometry the scene
  compiled.
- `MastKinematics` from
  `src/robot_cleaner/simulation/hardware_definition/kinematics.py`, and
  `ActuatorId` from `src/robot_cleaner/simulation/models.py`, published by the
  hardware-definition feature of the simulation epic. The whole-window executor
  turns a planned stroke into a mast position the mechanism can reach.
- `MastGuardrailKeepOutVolumeSet` and `P0_MAST_GUARDRAIL_PARAMETERS` from
  `src/robot_cleaner/runtime/features/mast_guardrail/models.py`, published by
  the runtime epic. The mast path planner searches the set, and the executor
  installs the mast poses it returns.
- `ReviewBox` from `src/robot_cleaner/simulation/models.py`, the box a
  review window draws. The plan view emits one per stroke; the MuJoCo viewer
  appends them to its own scene, so the plan is drawn over the window without
  entering the mechanism.
- `WorkingPosition` from
  `src/robot_cleaner/policy/features/navigation/planning/working_position.py`,
  published by the navigation feature. The entry point that runs a window stands
  the chassis at that position before the pass starts; the executor itself does
  not choose it.

## Owns

- `src/robot_cleaner/policy/features/cleaning/planning.py` —
  `VerticalPassPlanner` and the clipped-swath pane-coverage calculation.
- `src/robot_cleaner/policy/features/cleaning/safety.py` — the cleaning safety
  port and its stability-backed implementation.
- `src/robot_cleaner/policy/features/cleaning/pane_cleaning.py` —
  `PaneCleaningWorkflow`, its phases, water control, and its fault outcomes.
- `src/robot_cleaner/policy/features/cleaning/models.py` — the pane-local
  geometry, `PaneTarget`, `MastTargetPose`, `VerticalPass`, and
  `CleaningPathPlan`.
- `src/robot_cleaner/policy/features/cleaning/single_pane.py` — the fixed-seed
  single-pane case; the entry point that runs it supplies the simulator backend
  and the clock.
- `src/robot_cleaner/policy/features/cleaning/window/` — the whole-window path:
  its models, its top-first planner, and the mounted cleaning executor.
- `src/robot_cleaner/policy/features/cleaning/brush_pose/` — the optical
  channel's models and estimator: the marker arrangement, the ray-plane shape,
  the translation solve, and the named refusals. The camera adapter
  and the MuJoCo reader are shared with the simulation epic.
- The tests in `tests/general/policy/features/cleaning/`, and the
  generated-scene and MuJoCo checks of the whole-window path.
