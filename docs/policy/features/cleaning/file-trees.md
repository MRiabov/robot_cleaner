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
  single-pane workflow.
- `src/robot_cleaner/policy/features/cleaning/window_cleaning.py` — the mounted
  cleaning executor for a whole-window plan: it derives the window frame and
  panel geometry from the scene, executes the plan through `RuntimeController`,
  and measures swept pane coverage from observed contact.
- `src/robot_cleaner/policy/features/cleaning/models.py` — `PanePoint`,
  `PaneGeometry`, `ExteriorMemberInterval`, `MastTargetPose`, `PaneTarget`,
  `VerticalPass`, `CleaningPathPlan`.
- `tests/general/policy/features/cleaning/test_vertical_pass_planner.py`,
  `tests/general/policy/features/cleaning/test_complex_glazing_cleaning.py`, and
  `tests/general/policy/features/cleaning/test_pane_cleaning_workflow.py`,
  `tests/general/policy/features/cleaning/test_single_pane_scenario.py`.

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

## Generated

- `<case>.events.jsonl` — the JSONL event stream written by the cleaning entry
  point at `scripts/manual-verification/policy/features/cleaning/`, by default
  under the configured log directory.

The event stream is not committed. The fixed seed and the invocation's arguments
reproduce it.
