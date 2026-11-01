# Navigation file trees

## Owned

- `src/robot_cleaner/policy/features/navigation/authorization.py` —
  `DeterministicNavigationGate`, `SiteNavigationWorkflow`,
  `DeterministicOracleSiteGeometryProvider`, and the clock, event-sink,
  sequence, runtime-port, geometry-provider, and motion-executor ports.
- The
  [shared geometry primitives](../../../shared/geometry/primitives/README.md) —
  `Point2D`, `Polygon2D`, and the polygon and segment checks.
- `src/robot_cleaner/policy/features/navigation/models.py` —
  `LocalizationEstimate`, `WindowApproachPose`, `Trajectory2D`, `SiteGeometry`,
  `NavigationPolicyConfig`, `NavigationRejectionReason`, and
  `NavigationAuthorization`.
- `src/robot_cleaner/policy/features/navigation/site_navigation.py` — the
  fixed-seed two-window case; the simulator backend and clock are passed in by
  the entry point that runs it.
- `src/robot_cleaner/policy/features/navigation/planning/working_position.py` —
  `WorkingPosition`, `plan_working_position`, and the reachable span.
- `tests/general/policy/features/navigation/test_site_navigation.py`.
- `tests/mujoco/policy/features/navigation/test_working_position.py` — the
  measured stand-off search on the built mechanism.

## Documents

- `README.md` — the feature, what it consumes, and what it owns.
- `requirements.md` — the outcome, requirements, acceptance, and scope.
- `data-models.md` — the geometry, the estimate, the route, and the refusal set.
- `ADR.md` — the job site frame and the stop-in-place rule.
- `testing.md` — the integration tests and the planned motion end-to-end test.
- `file-trees.md` — this file.

## Shared

- `src/robot_cleaner/runtime/features/command_authorization/models/commands.py`
  — `DriveVelocityCommand` and `CommandAuthority`.
- `src/robot_cleaner/runtime/features/command_authorization/models/faults.py` —
  `CommandRejectionReason`.
- `src/robot_cleaner/runtime/features/command_authorization/models/workflow_state.py`
  — `WorkflowState`.
- `src/robot_cleaner/runtime/models.py` — `EventName` for the
  navigation decision, arrival, and stop events.
- `src/robot_cleaner/runtime/features/command_authorization/controller.py` —
  `RuntimeController`, which implements the runtime port this feature calls.
- The window approach poses that window order supplies, and the job order it
  drives against.

## Generated

- `navigation-events.jsonl` — the JSONL navigation event stream written by the
  navigation entry point at
  `scripts/manual-verification/policy/features/navigation/`, once one exists, by
  default under the configured output directory.
- `job-events.jsonl` and `job-summary.json` — the job record files the same run
  writes beside it.

None of these is committed. The fixed seed and the invocation's arguments
reproduce the run.
