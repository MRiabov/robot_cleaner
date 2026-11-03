# Cleaning file trees

## Owned

- `src/robot_cleaner/policy/features/cleaning/planning.py` —
  `VerticalPassPlanner`, `calculate_coverage`.
- `src/robot_cleaner/policy/features/cleaning/safety.py` — `CleaningSafetyGate`,
  `M4CleaningSafetyGate`, and the stability input port.
- `src/robot_cleaner/policy/features/cleaning/pane_cleaning.py` —
  `PaneCleaningWorkflow`, `PaneCleaningPhase`, `WaterState`,
  `PaneCleaningResult`.
- `src/robot_cleaner/policy/features/cleaning/single_pane.py` — the fixed-seed
  single-pane case: it composes one pane-cleaning run against the simulator
  backend and clock its entry point supplies.
- `src/robot_cleaner/policy/features/cleaning/window/models.py` —
  `CleaningStrokeRegion`, `RegionContactDepths`, `WindowCleaningPathPlan`, and
  `WindowPaneCoverageBreakdown`: the window-wide plan and its measured pane
  coverage.
- `src/robot_cleaner/policy/features/cleaning/window/planning.py` —
  `TopFirstWindowPlanner`: the top-first, window-wide stroke plan.
- `src/robot_cleaner/policy/features/cleaning/window/cleaning.py` —
  `WindowFrame`, `WindowTargetSet`, `build_window_target`, and
  `lateral_correction`: it derives the window frame, the panel geometry, and
  the frame regions from the scene, one region per proud window member
  ([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).
  Where the chassis stands to work the window is navigation's decision
  ([navigation ADR 03](../navigation/ADR.md#03-the-working-position-is-derived-not-a-constant)).
- `src/robot_cleaner/policy/features/cleaning/window/executor.py` —
  `WindowCleaningExecutor` and `prepare_window_cleaning`: it tracks the plan
  through `RuntimeController` at the mechanism rate, bounds the press on the
  carrier's clearance, baselines each stroke's joint effort in free space, and
  records every waypoint. The loop closes on the optical channel and refuses a
  waypoint when the channel is not usable.
- `src/robot_cleaner/policy/features/cleaning/brush_pose/models.py` —
  `BrushPoseEstimate`, `BrushPoseFrame`, `BrushPoseRig`, `MastReference`,
  `MarkerDetection`, `BrushPoseContract`, the marker specs, and the channel's
  refusal and source enums: the channel's contract.
- `src/robot_cleaner/policy/features/cleaning/brush_pose/estimator.py` —
  `BrushPoseEstimator`: the ray-plane shape, the planar constellation pose, the
  error bound, and the named refusals.
- `src/robot_cleaner/policy/features/cleaning/window/tracking.py` —
  `TrackedLane`: the time-parameterized reference a stroke is tracked against,
  with one eased segment per waypoint so the reference is at rest at a step and
  never asks the mast for a velocity it cannot deliver.
- `src/robot_cleaner/policy/features/cleaning/window/records.py` —
  `WindowCleaningResult`, `WindowStrokeResult`, `WindowWaypointResult`,
  `StrokeCreditRule`, `StrokePredicate`, `WaypointRefusal`, and
  `reward_sequence`: what a run measured, and how a stroke is judged on it.
- `src/robot_cleaner/policy/features/cleaning/window/review.py` —
  `plan_window_pass` and `WindowPassPlan`: the one plan both the run and the
  plan view use, including the per-region reach preflight that refuses the face
  when a required frame region cannot be seated.
- `src/robot_cleaner/policy/features/cleaning/window/presentation.py` —
  `STROKE_PHASE_COLOURS` and `plan_review_boxes`: the plan as non-colliding
  boxes for a 3D review window, with the reward window brightest.
- `src/robot_cleaner/policy/features/cleaning/models.py` — `PanePoint`,
  `PaneGeometry`, `ExteriorMemberInterval`, `MastTargetPose`, `PaneTarget`,
  `VerticalPass`, `CleaningPathPlan`.
- `tests/general/policy/features/cleaning/test_vertical_pass_planner.py`,
  `tests/general/policy/features/cleaning/window/test_top_first_window_planner.py`,
  `tests/general/policy/features/cleaning/test_complex_glazing_cleaning.py`,
  `tests/general/policy/features/cleaning/test_pane_cleaning_workflow.py`,
  `tests/general/policy/features/cleaning/test_single_pane_scenario.py`,
  `tests/general/policy/features/cleaning/window/test_waypoint_correction.py`,
  `tests/general/policy/features/cleaning/window/test_stroke_records.py`,
  `tests/general/policy/features/cleaning/window/test_window_plan_view.py`, and
  `tests/general/policy/features/cleaning/test_brush_pose_estimator.py`.
- `tests/environment_generation/policy/features/cleaning/test_window_surface_depths.py`
  and `tests/mujoco/policy/features/cleaning/test_window_stroke_record.py` — the
  generated-scene and MuJoCo checks of the whole-window path.
- `tests/mujoco/policy/features/cleaning/test_brush_pose_channel.py` — the
  optical channel on the built robot, against the simulator's own head pose.
- `tests/mujoco/simulation/mujoco/test_review_boxes.py` — the view-scene
  drawing appends boxes and never touches the compiled mechanism.
- `scripts/manual-verification/review_scene.py` — the live review instrument:
  a generated scene, a random spawn, freeform driving, and the `R`, `T`/`F`,
  `N`, `P`, `Y`, `G`, and `C` review keys. `--preset plan` and `--preset clean`
  are its special cases, implemented in `scripts/manual-verification/review/`.
- `scripts/manual-verification/policy/features/cleaning/view_window_plan.py` —
  the plan-only review entry point, a preset of `--preset plan`, and
  `clean_window.py --viewer` — the same plan drawn while the run progresses.

## Documents

- `README.md` — the executor, what it consumes, and what it owns.
- `requirements.md` — the outcome, requirements, acceptance, and scope.
- `data-models.md` — the pane geometry, the target, the plan, and the result.
- `ADR.md` — mast-motion ownership and water timing.
- `testing.md` — the integration tests and the planned end-to-end pass.
- `manual-verification.md` — the manual acceptance cases and the owner's verdict
  on each.
- `file-trees.md` — this file.

## Shared

- `src/robot_cleaner/runtime/features/stability/models.py` —
  `StabilityAssessment` and `StabilityReason`; owned by the runtime epic.
- `src/robot_cleaner/runtime/features/command_authorization/models/commands.py`,
  `.../results.py`, `.../workflow_state.py`, and `.../faults.py` — the actuator
  command, result, workflow state, physical mode, and fault contracts; owned by
  the runtime epic.
- `src/robot_cleaner/runtime/features/command_authorization/controller.py` —
  `RuntimeController`, the interface that executes an actuator command.
- `src/robot_cleaner/policy/features/cleaning/oracle_reference.py` —
  `PaneTargetProvider` and the oracle-backed pane target source that supplies
  geometry before perception exists.
- `src/robot_cleaner/runtime/models.py` — `EventName` for the cleaning
  phase, result, and fault events.
- `src/robot_cleaner/simulation/hardware_definition/kinematics.py` —
  `MastKinematics`, owned by the hardware-definition feature of the simulation
  epic; the whole-window executor converts a planned stroke into a reachable
  mast position.
- `src/robot_cleaner/simulation/models.py` — `ActuatorId`, owned by the
  simulation epic.
- `src/robot_cleaner/simulation/infrastructure/bindings/brush_pose_binding.py`
  — `IdealBrushPoseSensor`, the calibrated rig, and the ideal camera chain that
  projects the markers; owned by the simulation epic.
- `src/robot_cleaner/simulation/mujoco/brush_pose.py` — `BrushPoseReader`, which
  composes the reader from the built mechanism, holds one estimate per step, and
  maps it back to the scene frame.

## Generated

- `window-cleaning.json` — the plan, the measured pane coverage, the fault list,
  and the backend revision the whole-window case wrote, under the `artifacts/`
  directory beside
  `scripts/manual-verification/policy/features/cleaning/clean_window.py`.
- `window-plan.json` — the seed, profile, window, stand-off, plan, and drawn
  boxes the plan view wrote, under the `artifacts/` directory beside
  `scripts/manual-verification/policy/features/cleaning/view_window_plan.py`.

The file is not committed. The fixed seed, the window, and the stand-off
reproduce it.
