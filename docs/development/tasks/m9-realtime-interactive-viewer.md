# Agent Task: Real-Time Integrated Genesis Manual Control

Status: In progress
Owner: Software and simulation
Branch: `perf/m9-realtime-interactive-viewer`
Base: `origin/feature/m9-residential-manual-control`

## Outcome

The runtime-faithful O1--O9 Genesis manual-control scene advances at or above
0.95 simulated seconds per wall second after warm-up on the named i5-10210U
developer laptop while presenting the viewer at approximately 30 frames per
second. Physics remains at 100 Hz and manual commands retain bounded latency.

## Source Requirements

- Product requirement: [PRD](../../product/prd.md)
- Implementation milestone: [M9 LOAD-1B controller smoke](m9-load1b-controller-smoke.md)
- Owning architecture: [simulation architecture](../../software/simulation/architecture.md)
- Runtime authority: [robot runtime architecture](../../software/robot-runtime/architecture.md)
- Performance policy: [repository agent instructions](../../../AGENTS.md)

## Dependencies

- PR #192 / commit `8d72347aeee541aff640a9f0604a15cffba3e44a` must merge first.
- This change is a stacked PR targeting `feature/m9-residential-manual-control`.

## In Scope

- A reproducible full-scene benchmark that separates build, reset/settle,
  warm-up, physics-step, visualizer-update, viewer-frame, and memory costs.
- Measured decoupling of 100 Hz runtime physics from approximately 30 Hz visual
  synchronization when that is confirmed as the dominant cost.
- A bounded interactive viewer profile suitable for the named laptop.
- Simulator-neutral and Genesis-focused regression coverage.

## Out Of Scope

- Physics timestep, solver substeps, collision roles, terrain, robot
  articulation, semantic mapping, or deterministic safety changes.
- Qualification claims, model-backed policy claims, scene-content removal, or
  an alternate lightweight scene.
- Render-only evidence in place of the runtime-faithful interactive scene.

## Contracts And Invariants

- Genesis remains the sole owner of simulation time at a 0.01-second timestep.
- Every physics tick retains mechanism preparation, physics stepping, measured
  mechanism state sampling, and safety reconciliation.
- Viewer cadence and wall-clock pacing cannot alter policy or physics results.
- All O1--O9 semantics keep their existing rigid or kinematic runtime role.
- Benchmark A/B modes differ only in whether Genesis synchronizes the viewer
  from each measured physics tick.

## Acceptance Scenarios

### Scenario: Warm interactive control is real-time

- Given the full locked seed-811 O1--O9 runtime scene on the named laptop,
- When the viewer and physics loop have warmed up,
- Then simulated-time/wall-time is at least 0.95, the viewer presents at
  approximately 30 FPS, and sustained forward input produces approximately
  0.2 metres of travel per wall second.

### Scenario: Runtime semantics remain intact

- Given the optimized manual scene,
- When it builds, resets, steps, receives and releases commands, and stops,
- Then the same terrain, colliders, articulation, semantic mappings, safety
  reconciliation, timestep, and substep configuration remain active.

### Scenario: Missing visual synchronization is measurable

- Given fresh-process enabled and disabled benchmark modes,
- When each runs the same warm-up and measured full-scene steps,
- Then each report records sim/wall ratio, step p50/p95, viewer FPS, build and
  reset/settle durations, peak RSS, and rigid/kinematic semantic counts.

## Model And Data Work

Not applicable. This task changes developer simulation performance and owns no
model behavior, dataset, qualification attempt, or autonomy-gate result.

## Required Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/general/simulation/test_drive_genesis_robot.py tests/genesis/runtime/test_genesis_observation_reads.py tests/genesis/runtime/test_manual_viewer_controls.py tests/genesis/environment/test_final_runtime_control.py'
```

The exact local-laptop benchmark commands and results are recorded below after
the benchmark harness is committed. Long Genesis and CI validation remains
remote; only the explicitly bounded viewer measurement runs locally.

## Demonstration Or Evaluation Artifacts

- Fresh-process JSON reports for visualizer updates enabled and disabled.
- Post-change benchmark report with the same seed, profile, grade, warm-up, and
  measured-step counts.
- OS-level keyboard evidence and screenshots for final interactive parity.

These are developer performance and manual-interaction evidence only. They do
not satisfy M8, M9, or P0 qualification.

## Documentation Impact

This task records the measured viewer-loop contract here. Canonical simulation
architecture changes only if the accepted implementation introduces a durable
viewer scheduling boundary not already described there.

## Open Decisions And Escalation Points

- Visual cadence, resolution, and lighting changes require measured A/B
  evidence and screenshot review before adoption.
- Any optimization that would change a physical role or safety invariant is
  rejected rather than escalated as a performance tweak.

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
