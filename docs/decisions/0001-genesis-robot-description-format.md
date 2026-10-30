# 0001: Use URDF/Xacro For The Initial Genesis Robot Description

Status: Accepted; simulator-specific parts superseded by
[0018](0018-mujoco-simulation-backend.md) (URDF remains canonical; the
Genesis-specific adapter clauses move to MuJoCo) Date: 2026-07-11 Owner: Maksym
Riabov Related requirements: Software implementation plan, Milestone 3 Related
architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: #12

## Context

Milestone 3 requires a versioned articulated robot model that Genesis can load
while runtime and policy continue to use simulator-neutral semantic identifiers.
The description must represent the complete P0 assembly selected by
[Decision 0006](0006-genesis-p0-robot-model-and-drive.md) without depending on
production CAD or sim-to-real calibration. This record chooses the source
format; loading a URDF does not by itself accept the model or its movement.

Genesis 1.2.2 loads both URDF/Xacro and MJCF. The CPU/headless
import-and-contact evaluation loaded the primitive URDF as an 11-DOF articulated
entity: six free-base DOFs plus named yaw, elevation, extension, and two
stabilizer joints. Genesis preserved the required joint and link names when
`merge_fixed_links=False`.

## Decision Drivers

- Preserve stable semantic link and joint names across simulation and later
  hardware mappings.
- Maintain interoperability with common robotics tooling.
- Keep primitive collision and inertial data readable during early feasibility
  work.
- Allow later generated descriptions without maintaining two hand-authored
  dynamics formats.
- Avoid premature production CAD-to-dynamics automation.

## Considered Options

### Option 1: URDF/Xacro

URDF provides broad robotics-tool interoperability and expresses the primitive
articulated model needed for P0. Xacro can later remove repetition or consume
generated parameters without changing the canonical output format. Its
simulation-specific actuator and contact features are less expressive than MJCF,
so Genesis-specific settings must remain in adapter/configuration code rather
than custom URDF semantics.

### Option 2: MJCF

MJCF provides richer simulation-oriented defaults and actuator/contact
configuration. It would be reasonable if fixed Genesis URDF import, named-joint,
actuator, primitive-collision, or contact-stability tests exposed a blocking
limitation. Starting with MJCF would reduce interoperability with later
ROS-oriented tooling and make a second description path more likely before
those extra features are required.

## Decision

Use URDF as the checked-in canonical P0 robot description, with Xacro permitted
as a generation layer when repetition or parameter generation warrants it. Use
primitive collision geometry and explicit inertial data. Resolve Genesis-local
indices from stable joint/link names inside the Genesis adapter; simulator
indexes must not escape that adapter.

Do not maintain an independent MJCF copy. Revisit MJCF only if a measured
Genesis limitation blocks contact stability, actuator behavior, or scenario
fidelity.

## Consequences

### Positive

- The initial model loads successfully in Genesis 1.2.2 on the CPU backend.
- Joint/link names form an inspectable semantic mapping boundary.
- The model remains accessible to common robotics description tooling.
- Later Xacro generation can preserve the same produced URDF contract.

### Negative Or Cost

- Genesis free-base state uses seven position coordinates but six velocity DOFs,
  which the adapter must map explicitly.
- Fixed links must remain unmerged when their semantic frames are required.
- URDF does not encode every future Genesis contact/controller setting.
- The two-ended linear elevation actuator forms a closed loop with the mast and
  yaw plate, so the P0 URDF depicts it at the `75°` reference pose while using
  mast elevation angle as the independent generalized coordinate.
- The primitive model is not evidence of CAD parity or physical fidelity.

### Follow-Up Work

- Measure primitive contact stability across the Milestone 3 smoke scenarios.
- Add versioned dynamics parameters as stability work begins.
- Evaluate Xacro only when parameter reuse justifies a generation step.
- Record any Genesis limitation that would trigger an MJCF revisit.

## Validation And Revisit Trigger

The format decision is validated by a fixed-seed, headless CPU scenario that
loads the model, resolves every required semantic identifier, steps and resets
Genesis, reports joint limits and contacts, and reproduces reset state within
`1e-7` absolute tolerance in one environment. Robot-model and movement
acceptance additionally requires the visual, collision, drive, and articulation
criteria in `M3-R1`; loader validation cannot satisfy them.

Revisit this decision if Genesis cannot reproduce required contact behavior,
joint/controller semantics, or model-loading fidelity with URDF primitives, or
if maintaining interoperability creates a measured delivery cost greater than an
MJCF-only path.
