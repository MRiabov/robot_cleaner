# Agent Task: Real-Time Integrated Genesis Manual Control

Status: Measured optimization complete; target remains hardware-limited
Owner: Software and simulation
Branch: `perf/m9-realtime-interactive-viewer`
Base: `origin/feature/m9-residential-manual-control`
Pull request: #212

## Outcome

The runtime-faithful O1--O9 Genesis manual-control scene advances at or above
0.95 simulated seconds per wall second after warm-up on the named i5-10210U
developer laptop while presenting the viewer at approximately 30 frames per
second. Physics remains at 100 Hz and manual commands retain bounded latency.

## Source Requirements

- Product requirement: [PRD](../../product/prd.md)
- Implementation milestone:
  [M9 LOAD-1B controller smoke](m9-load1b-controller-smoke.md)
- Owning architecture:
  [simulation architecture](../../software/simulation/architecture.md)
- Runtime authority:
  [robot runtime architecture](../../software/robot-runtime/architecture.md)
- Performance policy: [repository agent instructions](../../../AGENTS.md)

## Dependencies

- PR #192 / commit `8d72347aeee541aff640a9f0604a15cffba3e44a` must merge first.
- PR #211 owns watertight collider derivation and must not be duplicated here.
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
- Every physics tick retains mechanism preparation and physics stepping. The
  original PR retained every-tick measured mechanism-state sampling and elastic
  reconciliation; the subsequent
  [development cadence follow-up](m9-development-safety-cadence-profiling.md)
  makes those simulator-only diagnostics profile-dependent.
- Viewer cadence and wall-clock pacing cannot alter policy or physics results.
- The manual viewer remains hidden through the mandatory initial reset and
  stationary-settlement gate, then is revealed exactly once before control
  authority starts; initialization motion is never presented as user motion.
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
just development-dispatch 'uv run --locked pytest -q tests/general/simulation/test_drive_genesis_robot.py tests/genesis/runtime/test_genesis_observation_reads.py tests/genesis/runtime/test_manual_viewer_controls.py tests/genesis/environment/test_final_runtime_control.py tests/genesis/environment/test_residential_load_contract.py'
just render-dispatch render-m8-final-runtime-viewer-smoke artifacts/milestone-8/final-runtime-control-deferred-viewer '811 dublin-street-close 3 artifacts/milestone-8/final-runtime-control-deferred-viewer'
```

The exact local-laptop benchmark commands and results are recorded below. Long
Genesis and CI validation remains remote; only the explicitly bounded viewer
measurement runs locally.

## Measured Result

All rows use seed 811, `dublin-street-close`, grade 3, a 0.01-second timestep,
three solver substeps, and the complete runtime-faithful O1--O9 scene on the
named Latitude 5410. Artifacts are local developer diagnostics and are not
committed or qualification evidence.

| Configuration | Sim/wall | Viewer FPS | Step p50 / p95 | Build | Reset | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original viewer update every tick | 0.055 | 0.82 | 0.037 / 1.073 s | 220.6 s | 53.4 s | 7,505 MiB |
| Visualizer disabled | 0.740 | 0.74 | 0.013 / 0.014 s | 153.1 s | 43.0 s | 7,935 MiB |
| 30 Hz schedule, automatic OpenGL | 0.126 | 1.01 | 0.013 / 0.947 s | 111.7 s | 27.7 s | 7,811 MiB |
| 30 Hz schedule, explicit GLX, final 100-step run | 0.780 | 7.02 active / 26.0 idle | 0.012 / 0.016 s | 98.7 s | 4.0 s | 7,819 MiB |

The accepted implementation reduces 1,645 visual semantics from 1,645
kinematic entities to 37 appearance-preserving kinematic render entities. It
sets the viewer target to 30 Hz at 960 by 540, disables interactive shadows,
updates presentation on exactly 30 of every 100 physics ticks, and selects GLX
before Genesis starts in the Linux interactive recipes. A 480 by 270 probe
reached only 7.3 FPS, so pixel fill is not the dominant remaining cost and the
lower-resolution profile was rejected.

The Genesis `MeshSet` audit found 29 imported-GLB placements backed by only
9 unique mesh revisions in the final stage. `MeshSet` is not used as the final
viewer representation because Genesis 1.2.2 materializes each supplied mesh as
a separate visual geometry, which would reverse the measured draw-unit
consolidation above. The useful decode-once portion of that design is retained:
the visual batch builder caches immutable imported templates by path and file
revision, eliminating 20 redundant decodes before producing the same 37 merged
render entities.

The acceptance target is not met on this laptop. Physics alone reaches about
0.74 simulated seconds per wall second, so 0.95 cannot be reached without
changing the accepted timestep, substeps, solver participation, or safety
sampling. The viewer can draw at 26 FPS while physics is idle but falls to
roughly 6--9 FPS under the CPU physics workload. This identifies shared CPU
capacity as the stable limiting stage. The implementation therefore preserves
physics fidelity and reports the measured ceiling rather than weakening the
scene or safety contract.

The final Xvfb OS-input evidence passed with one W press and release, 0.110 m
visible displacement, and 0.237 m/s effective wall-clock travel. Twenty
no-motion C press/release samples measured OS edge to applied-command latency
at 0.332 s p50 and 0.678 s p95. The movement-rate target is retained, but the
latency is not suitable for claiming responsive manual driving. Xvfb uses a
software presentation route rather than the laptop's hardware GLX context, so
these latency values are conservative capture-path evidence, not a hardware
viewer benchmark. The visually inspected before/held/released contact sheet
retains the integrated scene geometry and materials.

Representative commands:

```bash
DISPLAY=:0 XAUTHORITY=/run/user/1000/.mutter-Xwaylandauth.ELH8R3 \
  just benchmark-m8-final-scene disabled 811 dublin-street-close 3 30 100 \
  artifacts/performance/m9-integrated-viewer-baseline
DISPLAY=:0 XAUTHORITY=/run/user/1000/.mutter-Xwaylandauth.ELH8R3 \
  just benchmark-m8-final-scene scheduled 811 dublin-street-close 3 30 100 \
  artifacts/performance/m9-integrated-viewer-glx-v1
```

## Demonstration Or Evaluation Artifacts

- Fresh-process JSON reports for visualizer updates enabled and disabled.
- Post-change benchmark report with the same seed, profile, grade, warm-up, and
  measured-step counts.
- OS-level keyboard evidence and screenshots for final interactive parity at
  `artifacts/milestone-8/final-runtime-keyboard-evidence-optimized-v3/`.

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

- [x] Observable outcome is implemented and the unmet hardware target is
      measured.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
