# 0018: Bound The M8 Soft-Ground Experiment

Status: Accepted
Date: 2026-07-22
Owner: Maksym Riabov
Related requirements: `ENV-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: `feature/m8-runtime-qualification`

## Context

M8 requires a measured decision between the accepted rigid Genesis `Terrain`
representation and one supported localized deformable composition. Genesis
cannot assign PBD, MPM or FEM material directly to a `Terrain` morph. The
repository already uses the pinned PBD solver and rigid/PBD coupling for the
coarse cleaning brush, but it had no bounded ground experiment, repeated-state
evidence, cost comparison or explicit adoption rule.

The purpose of this gate is to find whether deformability changes a required
robot support or stability authorization. It is not a turf, soil, rutting or
bearing-capacity model and cannot be allowed to grow into custom physics.

## Decision Drivers

- Keep the rigid baseline on native Genesis `Terrain`.
- Exercise a built-in, two-way coupled soft solver beneath the complete robot.
- Bound the soft domain, particle size, step count, repetitions and cost.
- Feed measured wheel loads and chassis attitude into M4's real stability gate.
- Preserve every repeat and fail closed on mismatched fresh-process inputs.
- Adopt deformability only when it changes a required authorization with
  reproducible behavior and acceptable cost.

## Considered Options

### Option 1: Infer Deformability From Surface Semantics

This preserves conservative policy restrictions but does not execute the
required Genesis decision experiment.

### Option 2: Implement A Custom Soil Or Ground Solver

This exceeds P0 scope, lacks calibration data and duplicates supported Genesis
solver responsibilities.

### Option 3: Compare Native Terrain With A Localized PBD Elastic Patch

Use the same flat top profile in two fresh processes. The baseline places the
robot directly on native rigid `Terrain`. The candidate lowers that terrain by
the patch thickness, adds a bounded built-in PBD elastic volume with its bottom
particle layer attached to the terrain, and settles the same complete robot.

## Decision

Select Option 3 for the experiment. The candidate is deliberately a bounded
capability probe, not an accepted ground model. Each mode executes at least two
reset/settle repeats and records native-terrain runtime type, PBD and anchored
particle counts, wheel contacts and normal loads, chassis contact, roll/pitch,
maximum top-layer sinkage, M4 `safe_to_move`/`safe_to_clean` output and stable
reasons, build/step timings and peak RSS.

The comparator requires the same Genesis version, runner, seed, timestep,
substeps, settle count, repeat count, patch geometry and particle size. State
digests exclude wall-clock timings and quantize measured state at declared
precision. PBD adoption requires:

- repeatable baseline and candidate state digests;
- observed PBD displacement plus rigid-wheel support force;
- a changed M4 stability or authorization outcome;
- candidate build and median-step cost no more than five times baseline; and
- candidate peak RSS no more than twice baseline.

If equivalent measurements do not change authorization, coupling is absent,
reproducibility fails or cost exceeds those bounds, the result retains rigid
terrain plus conservative soft-ground semantics and records every reason. A
configuration mismatch is inconclusive rather than a retention decision.

The current-revision seed-812 comparison completed on the same identified host
with configuration parity and selected `RETAIN_RIGID_TERRAIN`. The rigid
baseline reproduced exactly. The localized PBD probe did not reproduce, showed
no rigid-wheel/PBD coupling, and required `23.3461` times the baseline median
step cost, while its build and peak-RSS ratios were `1.6941` and `1.1393`.
Every failed repeat remains in the raw record; this result does not adopt PBD or
claim a physical soil model.

## Consequences

### Positive

- The required gate is executable with pinned, already-integrated Genesis
  capabilities and the complete articulated robot.
- The safety result comes from M4 rather than a benchmark-specific proxy.
- A failed or expensive soft candidate remains useful retained evidence and is
  not filtered from the decision.

### Negative Or Cost

- The PBD patch is not calibrated soil and cannot establish real bearing
  capacity, traction, rut depth or sim-to-real behavior.
- Two fresh Genesis processes are required, and the localized-PBD run activates
  multi-solver coupling.
- Thresholds are conservative engineering bounds for P0, not physical product
  specifications.

### Follow-Up Work

- If localized PBD is retained rather than adopted, keep surface softness,
  confidence and sinkage risk as conservative policy semantics.
- If it is adopted, separately define where the bounded patch may appear in
  generated scenes; this decision alone does not authorize corpus use.

## Validation And Revisit Trigger

The gate closes only with two current-revision raw records and a configuration-
matched comparison artifact. Revisit the selected solver or cost bounds only
with measured evidence that the probe cannot answer the support/authorization
question; do not alter them to make a failed candidate pass.
