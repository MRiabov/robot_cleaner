# Navigation

## What this is

Motion inside the job site. The feature takes a window approach pose, the
current [job site](../../../glossary.md#job-site) geometry, and a localization
estimate, and it decides whether a trajectory from where the robot is to where
it wants to be may be driven. If it may, the robot drives it and stops at the
pose. If it may not, the robot stays where it is.

The geometry is five things: the stay region the robot may occupy, the no-go
regions it may not enter, the safe in-region terminal pose, the semantic
confidence of the geometry, and the time it was observed. A trajectory is valid
only when every point is inside the stay region, no segment crosses a no-go
region, and no part of it comes within the stop buffer of either.

A refusal is final for that trajectory. The workflow pauses in place, records
the reason, and never produces a substitute exit or recovery path, because the
most likely way to leave a job site is a recovery route invented by the thing
that is lost.

A [remote supervisor](../../../glossary.md#remote-supervisor) may ask for the
same motion, and the request goes through the same check. Local manual transit
is outside this feature.

## Read next

- [requirements](requirements.md)
- [data-models](data-models.md)
- [ADR](ADR.md)
- [testing](testing.md)
- [Manual verification](manual-verification.md)
- [file-trees](file-trees.md)
- [policy architecture](../../architecture.md) for where a policy proposal stops
  and the runtime starts

## Consumes

- `DriveVelocityCommand`, `CommandAuthority`, and `CommandRejectionReason` from
  `src/robot_cleaner/runtime/features/command_authorization/models/`, published
  by the runtime epic.
- `WorkflowState` from
  `src/robot_cleaner/runtime/features/command_authorization/models/workflow_state.py`.
- `EventName` from `src/robot_cleaner/runtime/models.py`.
- `NavigationRuntimePort` as implemented by `RuntimeController` from
  `src/robot_cleaner/runtime/features/command_authorization/controller.py`: the
  clock, the event sink, the sequence counter, the workflow state, the active
  authority, and the drive execution.
- `RuntimeSimulatorBackend` and `SimulationClock` from
  `src/robot_cleaner/runtime/features/control_loop/contract/`, and
  `SafetyInputs` from
  `src/robot_cleaner/runtime/features/control_loop/models/runtime_snapshot.py`,
  published by the runtime epic. The entry point that runs the two-window case
  supplies the backend and the clock.
- `SiteGeometry` from a geometry source: the oracle-backed source today, the
  estimated map when it exists.
- The window approach poses that window order supplies for the panes it selects.

## Owns

- `src/robot_cleaner/policy/features/navigation/authorization.py` —
  `DeterministicNavigationGate`, `SiteNavigationWorkflow`, the geometry-source
  ports, and the motion executor port.
- The
  [shared geometry primitives](../../../shared/geometry/primitives/README.md) —
  `Point2D` and `Polygon2D`.
- `src/robot_cleaner/policy/features/navigation/models.py` —
  `LocalizationEstimate`, `WindowApproachPose`, `Trajectory2D`, `SiteGeometry`,
  `NavigationPolicyConfig`, `NavigationRejectionReason`, and
  `NavigationAuthorization`.
- `src/robot_cleaner/policy/features/navigation/site_navigation.py` — the
  fixed-seed two-window case; the entry point that runs it supplies the
  simulator backend and the clock.
- The tests in
  `tests/general/policy/features/navigation/test_site_navigation.py`.
