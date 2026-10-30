# Agent Task: Model The Elastic Telescopic Mast In Genesis

Status: Accepted through integrated R5E runtime verification
Owner: Maksym Riabov
Branch: `feature/m3-r3e-elastic-mast`
Base: `origin/main` after the merged R5 batch

## Outcome

The extended carbon-fiber telescopic mast bends under gravity, cleaning-head,
brush-contact, hose, and bounded lateral reference loads in Genesis, then
recovers with finite damped behavior. Deflection is observable by runtime and
policy code and is included in stability, reach, alignment, and contact
evaluation. The result is explicitly a software mechanical abstraction until
physical tube, laminate, joint, payload, and load measurements calibrate it.

This is a major mechanics task, not an incidental property of the R1 visual
model. R1 retains rigid three-dimensional mast stages and does not select or
quietly implement an elastic representation.

## Source Requirements

- Product requirement: [ARM-013](../../product/prd.md#112-arm-and-reach).
- Implementation milestone: [M3-R1](p0-genesis-robot-mobility.md), between
  rigid articulation and brush/contact or runtime acceptance.
- Owning architecture:
  [Simulation architecture](../../software/simulation/architecture.md#11-p0-robot-model-and-motion)
  and
  [hardware architecture](../../hardware/architecture.md#5-water-fed-pole-assembly).
- Related decision:
  [hardware-definition ADR 02](../../simulation/hardware-definition/ADR.md#02-accepted-motion-comes-from-the-represented-mechanism).

## Dependencies

- The complete R1 articulated robot, including the approximately `1.5 m`
  contracted and `6.5 m` full-reach mast geometry, must be accepted first.
- Representative cleaning-head, camera, hose, cable, collar, and moving-stage
  mass estimates must exist before selecting compliance parameters.
- Reference gravity, brush-contact, hose-drag, and lateral/wind load cases must
  be named before comparing representations.

## In Scope

- Compare at least a one-dimensional beam/FEM representation, a reduced-order
  rigid-segment beam with compliant joints, and any viable Genesis-native
  deformable representation.
- Select the lowest-cost representation that preserves load-dependent
  three-dimensional head displacement, bending in both transverse directions,
  damped recovery, collision/contact coherence, and stable attachment to the
  articulated telescope and rigid cleaning head.
- Determine versioned tube outside diameters, wall thicknesses, laminate or
  effective orthotropic properties, stage overlap, collars/joints, mass
  distribution, payload, damping, and solver parameters from cited inputs.
- Expose simulator-neutral mast-deflection observations and named excessive-
  deflection/non-recovery faults needed by stability and policy code.
- Produce fixed-seed direct Genesis load, release, contact, and failure evidence
  before runtime integration.

## Out Of Scope

- Production composite design, laminate certification, supplier selection,
  clamp detailing, fatigue life, destructive testing, or formal sim-to-real
  validation.
- Treating a single root hinge, visual animation, assigned bend coordinates, or
  an infinitely rigid pole as accepted elastic-mast evidence.
- Tuning against the sealed policy qualification suite.

## Contracts And Invariants

- Geometry and mechanics use metres, kilograms, seconds, radians, newtons, and
  SI-derived units.
- Extension remains one simulator-neutral semantic coordinate even if Genesis
  uses multiple telescope or beam coordinates internally.
- Elastic deformation is passive and load-dependent. Accepted trajectories may
  initialize the articulated fixture but may not assign elastic coordinates.
- Chassis driving and mast operation remain mutually exclusive.
- Low-confidence or missing load/deflection state fails closed at the owning
  deterministic stability boundary.
- A representation must preserve the visible and collision-bearing 3D mast;
  a 1D beam may own mechanics only when the 3D geometry follows it coherently.
- Solver timestep, convergence, energy behavior, and compute cost are recorded.
  A stable-looking render without finite mechanical state is not acceptance.

## Acceptance Scenarios

### Scenario: Full-reach gravity and head load

- Given: the fixed-seed robot at full documented reach, with versioned tube,
  joint, head, camera, collar, cable, and hose mass inputs.
- When: Genesis settles under gravity without assigned elastic coordinates.
- Then: the mast produces finite non-zero head deflection, remains within its
  strain/curvature/deflection bounds, and reaches a recorded equilibrium.

### Scenario: Transverse load and recovery

- Given: the settled full-reach mast and a named facade-normal or lateral load.
- When: the load is applied for a bounded interval and removed.
- Then: head displacement and internal deformation follow the load direction,
  remain finite, and return within a preregistered tolerance of the gravity-only
  equilibrium within a bounded simulation time without growing oscillation.

### Scenario: Excessive or numerically invalid load

- Given: a load outside the validated envelope or a solver state that becomes
  non-finite, non-convergent, or non-recovering.
- When: the next deterministic observation is produced.
- Then: execution fails closed with a structured excessive-deflection or
  invalid-mechanics fault; the attempt cannot count as successful contact or
  autonomous completion.

## Model And Data Work

Not applicable to ML. Mechanical parameter provenance and calibration data are
still mandatory inputs to this simulation task.

## Required Verification

```bash
just check
```

Additional verification:

- Fixed-seed direct Genesis gravity, transverse-load, release, and excessive-
  load cases at contracted, intermediate, and full extension.
- A timestep/convergence study and compute-cost comparison for every candidate
  representation taken to the decision gate.
- Independent visual inspection of the actual 3D mast and head deformation.

## Demonstration Or Evaluation Artifacts

A versioned manifest records robot and geometry revisions, representation,
material/tube inputs, mass distribution, loads, seed, timestep, solver settings,
head trajectories, deformation extrema, recovery time, faults, and raw ordered
renders or state samples.

## Documentation Impact

- Update the product, simulation, hardware, runtime, and stability contracts
  only after the representation decision and measured Genesis result.
- Add a decision record for the selected elastic representation because it
  changes mechanics, numerical conventions, observations, and later policy
  inputs.

## Open Decisions And Escalation Points

- One-dimensional beam/FEM, reduced rigid segments, or Genesis-native
  deformable body.
- Tube outside diameters, wall thicknesses, stage-specific laminate/effective
  properties, overlap, collars, and boundary conditions.
- Required fidelity for shear, anisotropy, joint play, local ovalisation,
  buckling, hose/cable coupling, and wind loading.
- Reference loads and acceptable head-deflection/recovery bounds.
- Whether the selected representation can meet the CPU budget without weakening
  physical or deterministic-safety requirements.

Do not select these alternatives from visual plausibility alone. Escalate with
the comparison evidence when the cheapest credible representation is known.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated P2 composite-design work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.

## Implemented Result — 2026-07-16

[hardware-definition ADR 03](../../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)
selects a passive reduced rigid beam with nominal `0.25 m` collision-bearing
segments and orthogonal Genesis bending joints. The five estimated `1.5 m`
tubes retain their real overlap: all are nested at `1.5 m` contracted reach and
each successive stage travels `1.25 m` to produce `6.5 m` full reach. Passive
stiffness is derived from the overlap-aware `EI`; damping is derived from the
represented downstream inertia. Elastic coordinates are never assigned.

The fixed-seed `brush-hose-lateral-reference-v1` case combines a `2 N` tip
brush/contact component, `3 N` orthogonal lateral component, and `0.15 N/m`
distributed hose-drag component. Contracted, intermediate, and full-reach
Genesis results all remain finite and recover without faults. Full reach
measures `0.097455 m` combined head displacement against the independent
`0.087319 m` stepped-beam reference, with `0.000136 m` recovery error and
`0.001479 m/s` residual speed after five seconds. Gravity alone produces
`0.075663 m` full-reach head displacement from the undeformed pose.

The direct evidence command is:

```bash
PYTHONPATH=src .venv/bin/python scripts/robot/evaluate_genesis_elastic_mast.py \
  --output-dir /tmp/m3-r3e-elastic-mast
```

It writes a hash-bound manifest plus undeformed, gravity, loaded, and recovered
renders from the actual physics chain. R5E subsequently integrated that passive
mechanics chain into the articulated R5 robot, coupled the R4 contact head, and
routed observations and faults through the simulator-neutral runtime boundary.
On 2026-07-17 the integrated five-substep R5E gravity/load/recovery and
fail-closed test passed in `57.49 s` wall time with `1.020 GB` peak RSS, and
`just check` passed at the combined revision. R6's M5 and M7 reruns also pass;
their remaining gate is the parent task's independent current-digest R1/R2
review and final integrated CI, not elastic-mast implementation.
