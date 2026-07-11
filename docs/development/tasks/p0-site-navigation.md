# Agent Task: Site-Bounded Autonomous Navigation

Status: Complete
Owner: Maksym Riabov
Branch: `feature/p0-site-navigation`
Base: `origin/main`

## Outcome

The P0 policy can autonomously and remotely assist a robot between stable window
approach poses only while a current, confident semantic site model proves every
trajectory remains inside the operating region, outside no-go geometry, and
inside the configured boundary buffer.

## Source Requirements

- Product requirements: [MOB-008](../../product/prd.md#111-mobility), [MOB-014](../../product/prd.md#111-mobility), and [MOB-015](../../product/prd.md#111-mobility).
- Implementation milestone: [Milestone 7](../../software/implementation-plan.md#milestone-7-site-bounded-autonomous-navigation).
- Owning architecture: [semantic site boundary](../../software/robot-runtime/architecture.md#73-semantic-site-boundary) and [simulation runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Coordinate convention: [Decision 0003](../../decisions/0003-site-navigation-local-frame.md).

## Contracts And Invariants

- Geometry and localization are immutable simulator-neutral Pydantic contracts in a local XY metre frame.
- Low confidence, stale/future data, boundary-buffer encroachment, no-go geometry, and site exit fail closed before a drive command is proposed.
- Autonomous and remote-assisted requests share the same deterministic gate; local manual transit is outside this M7 policy.
- A rejected trajectory pauses in place and emits a stable reason; it never substitutes an exit or recovery path.
- A deterministic oracle provider supplies fixed scenario geometry only. It never authorizes motion by itself.

## Acceptance Scenarios

### Scenario: Two-window autonomous job

- Given: a fixed-seed oracle site, current local pose, and two reachable window approach poses.
- When: the M7 scenario sequences the M6 job.
- Then: it visits both approach poses, records both panes complete, and returns only to the configured safe in-region completion pose.

### Scenario: Boundary uncertainty or prohibited trajectory

- Given: stale/low-confidence localization or a trajectory touching a no-go region, site edge, or buffer.
- When: autonomy or remote assistance proposes that route.
- Then: the gate rejects it with a stable reason and pauses without forwarding a drive command.

## Required Verification

```bash
just check
PYOPENGL_PLATFORM=egl uv run --locked pytest tests/rendering/test_genesis_robot_render.py -q
```

## Demonstration Or Evaluation Artifacts

`uv run --locked robot-cleaner site-navigation-demo --seed 23` writes separate
navigation and job JSONL streams with a job summary and scenario manifest.

## Delivered Evidence

The M7 scenario deterministically visits `window.west` and `window.east`, marks
both panes complete in the M6 job ledger, and ends at `(1.0 m, 1.0 m)` inside
the site frame. Its acceptance tests cover no-go crossings from autonomous and
remote authority, low semantic/localization confidence, stale semantic and
localization observations, boundary buffers, frame mismatches, completion, and
fault/connectivity stop-in-place behavior.
