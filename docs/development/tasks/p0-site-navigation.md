# Agent Task: Site-Bounded Autonomous Navigation

Status: Deterministic contracts implemented; Genesis navigation acceptance
invalidated Owner: Maksym Riabov Branch: `feature/p0-site-navigation` Base:
`origin/main`

## Outcome

The P0 policy can autonomously and remotely assist a robot between stable window
approach poses only while a current, confident semantic site model proves every
trajectory remains inside the operating region, outside no-go geometry, and
inside the configured boundary buffer.

## Source Requirements

- Product requirements: [MOB-008](../../product/prd.md#111-mobility),
  [MOB-014](../../product/prd.md#111-mobility), and
  [MOB-015](../../product/prd.md#111-mobility).
- Implementation milestone:
  [Milestone 7](../../software/implementation-plan.md#milestone-7-site-bounded-autonomous-navigation).
- Owning architecture:
  [semantic site boundary](../../software/robot-runtime/architecture.md#73-semantic-site-boundary)
  and
  [simulation runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Coordinate convention:
  [navigation ADR 01](../../policy/features/navigation/ADR.md#01-job-site-geometry-is-in-a-named-local-xy-metre-frame).

## Dependencies

- M6 supplies stable job, window, and pane state.
- The M7 site-frame, semantic-boundary, approach-pose, and deterministic route
  contracts are implemented.
- Final acceptance requires accepted
  [`M3-R1`](./p0-genesis-robot-mobility.md) complete model, wheel-propelled
  drive, and runtime binding, followed by the `R6` Genesis-backed rerun that
  moves the instantiated chassis. The existing fake-environment scenario is
  not sufficient.
- Navigation may use the recorded `visual_only` brush capability to avoid PBD
  cost when no cleaning contact occurs. Such a run proves navigation only and
  cannot be reused as pane-cleaning or brush-contact evidence.

## Contracts And Invariants

- Geometry and localization are immutable simulator-neutral Pydantic contracts
  in a local XY metre frame.
- Low confidence, stale/future data, boundary-buffer encroachment, no-go
  geometry, and site exit fail closed before a drive command is proposed.
- Autonomous and remote-assisted requests share the same deterministic gate;
  local manual transit is outside this M7 policy.
- A rejected trajectory pauses in place and emits a stable reason; it never
  substitutes an exit or recovery path.
- A deterministic oracle provider supplies fixed scenario geometry only. It
  never authorizes motion by itself.

## Acceptance Scenarios

### Scenario: Two-window autonomous job

- Given: a fixed-seed oracle site, current local pose, two reachable window
  approach poses, and the accepted M3 Genesis robot/controller revisions.
- When: the M7 scenario sequences the M6 job and dispatches authorized drive
  commands through the Genesis environment.
- Then: measured Genesis body motion visits both approach poses, records both
  panes complete, and returns only to the configured safe in-region completion
  pose. Every transition reconciles displacement, heading, contact/collision
  state, and command results.

### Scenario: Boundary uncertainty or prohibited trajectory

- Given: stale/low-confidence localization or a trajectory touching a no-go
  region, site edge, or buffer.
- When: autonomy or remote assistance proposes that route.
- Then: the gate rejects it with a stable reason and pauses without forwarding a
  drive command.

## Required Verification

```bash
just check
PYOPENGL_PLATFORM=egl uv run --locked pytest tests/rendering/robot/test_genesis_robot_render.py -q
PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner site-navigation-demo \
  --seed 23 --environment genesis --artifact-dir /tmp/site-navigation
```

The Genesis environment option and artifact are required remediation
deliverables; they do not exist in the currently delivered M7 command.

## Demonstration Or Evaluation Artifacts

The existing `uv run --locked robot-cleaner site-navigation-demo --seed 23`
writes separate navigation and job JSONL streams with a job summary and scenario
manifest. It remains deterministic reference evidence for route validation and
job sequencing, not final robot-movement evidence. Reacceptance also requires a
Genesis per-step motion trace from the command above.

## Acceptance Invalidation

The previous `Complete` status was invalidated on 2026-07-13. The scenario uses
`FakeEnvironment` and directly advances its abstract localization between route
waypoints. It therefore proves semantic boundary enforcement, route rejection,
job sequencing, and deterministic event behavior, but it does not prove that
the Genesis chassis can translate, turn, stop, remain stable, or interact with
terrain and obstacles. Command acceptance or final coordinates in the fake site
frame cannot close the Milestone 7 navigation gate.

## Delivered Evidence

The deterministic reference scenario visits `window.west` and `window.east`,
marks both panes complete in the M6 job ledger, and ends its abstract
localization at `(1.0 m, 1.0 m)` inside the site frame. Tests cover no-go
crossings from autonomous and remote authority, low semantic/localization
confidence, stale semantic and localization observations, boundary buffers,
frame mismatches, completion, and fault/connectivity stop-in-place behavior.

This evidence remains accepted only for the simulator-neutral M7 contracts. The
task returns to complete status only after `M3-R1` passes and the same
observable job outcome is reproduced by measured Genesis chassis motion without
direct fake-localization mutation.
