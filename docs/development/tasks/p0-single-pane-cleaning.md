# Agent Task: Autonomous Single-Pane Cleaning

Status: In progress
Owner: Maksym Riabov
Branch: `feature/p0-single-pane-cleaning`
Base: `origin/main`; final integration depends on the M4 safety-gate contract

## Outcome

An autonomous policy can use exact scenario geometry to align to, clean, and
retract from one rectangular pane with a deterministic vertical coverage plan.
It produces a replayable path result, keeps water enabled only for active
cleaning, and reaches a defined safe outcome for pause, abort, E-stop, and
injected cleaning faults.

## Source Requirements

- Product requirement: [Story 5: Autonomous Pane Cleaning](../../product/prd.md#story-5-autonomous-pane-cleaning), [Story 6: Water Supply Flexibility](../../product/prd.md#story-6-water-supply-flexibility), and [P0 safety requirements](../../product/prd.md#112-safety-and-stability).
- Implementation milestone: [Milestone 5](../../software/implementation-plan.md#milestone-5-autonomous-pane-cleaning).
- Owning architecture: [runtime state and mode separation](../../software/robot-runtime/architecture.md#31-state-model), [runtime authority](../../software/robot-runtime/architecture.md#34-command-and-safety-authority), [alignment](../../software/implementation-plan.md#63-alignment), [cleaning](../../software/implementation-plan.md#64-cleaning), and [simulation runtime integration](../../software/simulation/architecture.md#7-runtime-integration).
- Related decisions: [Decision 0001](../../decisions/0001-genesis-robot-description-format.md).

## Dependencies

- M2 runtime command authority and water interlocks are present on `origin/main`.
- M3 simulator-neutral Genesis adapter is present on `origin/main`.
- M4 must publish the authoritative versioned stability-gate contract before this branch replaces its deterministic fake and claims its final integration acceptance gate. Merge M4 before this branch's final integration commit, or rebase this branch onto the committed M4 contract.

## In Scope

- Typed pane-local rectangular geometry, bounded mast target poses, and stable pane/frame identifiers.
- Oracle geometry, cleaning-start pose, retraction pose, and deterministic pane-local to mast-target mapping.
- Configurable vertical serpentine passes, overlap, boundary validation, and exact clipped-swath coverage calculation.
- A pane-cleaning state machine using simulator-neutral runtime commands and an injected M4 safety-gate protocol.
- Water, pause/resume/abort, contact-loss, force-spike, low-water, actuator-limit, and E-stop behavior with structured events.
- Fixed-seed single-pane fake and Genesis scenario assets, executable demonstration, and deterministic tests.

## Out Of Scope

- Stability, wind, load, support-polygon, or uncertainty calculation. M4 owns all production safe-to-clean decisions.
- Production perception, pane inference, model providers, multi-pane sequencing, navigation, detailed cleaning-fluid/dirt physics, physical firmware, and HIL.
- Claims about real-world cleaning quality or sim-to-real validation.

## Contracts And Invariants

- Pane-local coordinates use metres with origin at the pane's lower-left corner; `+x` points right and `+y` points upward when viewing the exterior pane face.
- Oracle providers use stable pane/frame identifiers and bounded `MastTargetPose` values; they do not expose Genesis APIs or raw actuator effort.
- The planner records only vertical path segments. It fails validation when a path leaves the pane or coverage is below the configured threshold.
- Every mast movement and water-enable transition requires a current `safe_to_clean` decision from the injected M4-compatible gate. M5 does not derive stability from its own inputs.
- A missing, stale, future-dated, denied, or out-of-envelope gate decision fails closed: water is disabled and the workflow pauses before another cleaning command.
- Water may be enabled only while runtime workflow state is `CLEANING`, physical mode is `MAST_OPERATION`, the safety decision is current, and water state is available.
- Pause, abort, and E-stop immediately request the runtime safe halt, disabling water. Resume returns through an explicit runtime transition and reauthorizes before water may be enabled again.
- Contact loss and low water pause for intervention; force spike and actuator limit enter runtime fault lockout. Every outcome is evented using simulation time.

## Acceptance Scenarios

### Scenario: Deterministic rectangular-pane completion

- Given: a fixed-seed oracle pane, current safety inputs, and an M4-compatible gate that authorizes the bounded target poses.
- When: the workflow stabilizes, aligns, enables water, executes its vertical passes, disables water, and retracts.
- Then: the runtime completes without routine human confirmation, all path points remain in the pane, coverage meets the configured threshold, water is off at completion, and the event stream is repeatable.

### Scenario: Unsafe or stale cleaning authorization

- Given: the workflow is aligned or cleaning.
- When: M4 returns a denied, stale, future-dated, or out-of-envelope `safe_to_clean` decision.
- Then: no further mast command reaches the adapter, water is disabled, the workflow pauses, and its structured event names the supplied reason code.

### Scenario: Injected cleaning fault

- Given: water is enabled during a cleaning pass.
- When: the scenario injects contact loss, force spike, low water, actuator limit, pause, abort, or E-stop.
- Then: the specified pause, fault-lockout, manual-recovery, or E-stop outcome occurs; water is disabled; and the deterministic event stream identifies the fault and simulation timestamp.

## Required Verification

```bash
just check
```

Additional verification:

```bash
uv run --locked robot-cleaner single-pane-demo --seed 17 --events-path /tmp/single-pane-events.jsonl
```

The final integration batch also runs the Genesis single-pane scenario with its
fixed manifest after M4's real safety provider is available.

## Demonstration Or Evaluation Artifacts

The executable demonstration writes a JSONL event stream. Its scenario manifest
records seed, pane geometry revision, planner configuration, and M4 parameter
revision. The first fake-gate demonstration is not final M4 integration evidence.

## Documentation Impact

This task document records M5's temporary safety dependency and coordinate
contract. The implementation plan remains the milestone owner. Runtime and
simulation architecture documentation will be updated with final provider and
Genesis integration details once M4's committed contract is adopted.

## Open Decisions And Escalation Points

- M4 owns the final safety decision schema, reason-code enum, parameter revision, and conservative freshness/uncertainty semantics. This implementation must adapt rather than fork those choices.
- Exact Genesis pane mounting and inverse kinematic mapping must preserve the pane-local contract. Any new coordinate-frame convention requires the owning simulation/runtime documentation or a decision record.
- Detailed water-flow, dirt, brush compliance, and physical quality remain excluded from P0.

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
