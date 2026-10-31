# Navigation file trees

## Owned

- `src/robot_cleaner/policy/navigation/authorization.py` —
  `DeterministicNavigationGate`, `SiteNavigationWorkflow`,
  `DeterministicOracleSiteGeometryProvider`, and the clock, event-sink,
  sequence, runtime-port, geometry-provider, and motion-executor ports.
- `src/robot_cleaner/contracts/jobs/navigation.py` — `Point2D`, `Polygon2D`,
  `LocalizationEstimate`, `WindowApproachPose`, `Trajectory2D`, `SiteGeometry`,
  `NavigationPolicyConfig`, `NavigationRejectionReason`,
  `NavigationAuthorization`, and the polygon and segment checks.
- `src/robot_cleaner/orchestration/scenarios/site_navigation.py` — the
  fixed-seed two-window scenario and its manifest.
- `src/robot_cleaner/orchestration/cli/main.py` — the `site-navigation-demo`
  invocation.
- `tests/general/orchestration/test_site_navigation.py`.

## Documents

- `README.md` — the feature, what it consumes, and what it owns.
- `requirements.md` — the outcome, requirements, acceptance, and scope.
- `data-models.md` — the geometry, the estimate, the route, and the refusal set.
- `ADR.md` — the job site frame and the stop-in-place rule.
- `testing.md` — the integration tests and the planned motion end-to-end test.
- `file-trees.md` — this file.

## Shared

- `src/robot_cleaner/contracts/control/commands.py` — `DriveVelocityCommand` and
  `CommandAuthority`.
- `src/robot_cleaner/contracts/control/faults.py` — `CommandRejectionReason`.
- `src/robot_cleaner/contracts/control/state.py` — `WorkflowState`.
- `src/robot_cleaner/contracts/control/events.py` — `EventName` for the
  navigation decision, arrival, and stop events.
- `src/robot_cleaner/runtime/control/controller.py` — `RuntimeController`, which
  implements the runtime port this feature calls.
- The window approach poses that window order supplies, and the job order it
  drives against.

## Generated

- `navigation-events.jsonl` — the JSONL navigation event stream written by the
  `site-navigation-demo` invocation, by default under the configured output
  directory.
- `job-events.jsonl` and `job-summary.json` — the job record files the same
  scenario writes beside it.
- `scenario-manifest.json` — the seed, the geometry revision, the policy
  configuration, and the scenario revision.

None is committed. The manifest is what makes a run reproducible.
