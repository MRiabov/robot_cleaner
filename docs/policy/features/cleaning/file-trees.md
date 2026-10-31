# Cleaning file trees

## Owned

- `src/robot_cleaner/policy/cleaning/planning.py` — `VerticalPassPlanner`,
  `calculate_coverage`.
- `src/robot_cleaner/policy/cleaning/safety.py` — `CleaningSafetyGate`,
  `M4CleaningSafetyGate`, and the stability input port.
- `src/robot_cleaner/orchestration/jobs/pane_cleaning.py` —
  `PaneCleaningWorkflow`, `PaneCleaningPhase`, `WaterState`,
  `PaneCleaningResult`.
- `src/robot_cleaner/orchestration/scenarios/single_pane.py` — the fixed-seed
  single-pane scenario and its manifest.
- `src/robot_cleaner/contracts/jobs/cleaning.py` — `PanePoint`, `PaneGeometry`,
  `ExteriorMemberInterval`, `MastTargetPose`, `PaneTarget`, `VerticalPass`,
  `CleaningPathPlan`.
- `tests/general/policy/test_vertical_pass_planner.py`,
  `tests/general/policy/test_complex_glazing_cleaning.py`, and
  `tests/general/orchestration/test_pane_cleaning_workflow.py`,
  `tests/general/orchestration/test_single_pane_scenario.py`.

## Documents

- `README.md` — the executor, what it consumes, and what it owns.
- `requirements.md` — the outcome, requirements, acceptance, and scope.
- `data-models.md` — the pane geometry, the target, the plan, and the result.
- `ADR.md` — mast-motion ownership and water timing.
- `testing.md` — the integration tests and the planned end-to-end pass.
- `verification.md` — the manual acceptance cases and the owner's verdict on
  each.
- `file-trees.md` — this file.

## Shared

- `src/robot_cleaner/contracts/control/stability.py` — `StabilityAssessment` and
  `StabilityReason`; owned by the runtime epic.
- `src/robot_cleaner/contracts/control/commands.py`, `.../results.py`,
  `.../state.py`, and `.../faults.py` — the actuator command, result, workflow
  state, physical mode, and fault contracts; owned by the runtime epic.
- `src/robot_cleaner/runtime/control/controller.py` — `RuntimeController`, the
  interface that executes an actuator command.
- `src/robot_cleaner/policy/reference/oracle.py` — `PaneTargetProvider` and the
  oracle-backed pane target source that supplies geometry before perception
  exists.
- `src/robot_cleaner/contracts/control/events.py` — `EventName` for the cleaning
  phase, result, and fault events.

## Generated

- `<scenario>.events.jsonl` — the JSONL event stream written by the
  `single-pane-demo` and `genesis-single-pane-demo` invocations, by default
  under the configured log directory.
- `<scenario>.manifest.json` — the scenario manifest written beside it: seed,
  pane geometry revision, planner configuration, and the stability parameter
  revision.

Neither is committed. The manifest is what makes the event stream reproducible.
