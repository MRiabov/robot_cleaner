# Agent Task: Model The Elastic Telescopic Mast In Genesis

Status: Proposed; intentionally not implemented in `M3-R1/R1`
Owner: Maksym Riabov
Branch: `feature/m3-elastic-mast`
Base: merged `M3-R1/R1` articulated-model batch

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
- Owning architecture: [Simulation architecture](../../software/simulation/architecture.md#11-p0-genesis-robot-model-and-motion)
  and [hardware architecture](../../hardware/architecture.md#5-water-fed-pole-assembly).
- Related decision: [Decision 0006](../../decisions/0006-genesis-p0-robot-model-and-drive.md).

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

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated P2 composite-design work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
