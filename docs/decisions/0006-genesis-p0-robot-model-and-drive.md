# 0006: Use An Articulated URDF, Differential Drive, And Coarse PBD Brush For P0

Status: Accepted; simulator-specific parts superseded by [0018](0018-mujoco-simulation-backend.md) (the articulated URDF and differential drive stand; the coarse PBD brush is replaced by a compliant tuft array)
Date: 2026-07-14
Owner: Maksym Riabov
Related requirements: `ROB-001` through `ROB-006`, `MOB-017`, `ARM-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: [#93](https://github.com/MRiabov/robot_cleaner/pull/93)

## Context

The first Milestone 3 implementation loaded a primitive URDF but did not model
or actuate a mobile robot. Its wheels are fixed visual cylinders, its supports
are invisible proxies, its mast actuator is decorative, chassis commands write
free-base velocity, and mast commands assign final joint coordinates. Further
runtime plumbing cannot determine whether Genesis can stably simulate the
mechanism that later navigation and cleaning work actually require.

The supplied hardware reference shows a compact four-wheel chassis with a
rotating mast base, inclined telescopic pole, cleaning head, camera roles, and
an elevation actuator. It does not specify steering knuckles, suspension,
individual motor layout, detailed stabilizer linkage, tyre properties, or
production inertial parameters. P0 therefore needs a definite, implementable
simulation abstraction without pretending those unknowns are settled physical
design.

The cleaning head has the same problem at a smaller scale. A solid blue box is
not a brush, but thousands of individually simulated bristles would consume CPU
without supplying calibrated cleaning physics. The pinned Genesis version
supports a coarse `PBD.Elastic` volume, rigid-PBD coupling, and attachment of
selected PBD particles to a rigid link.

## Decision Drivers

- Make the robot itself, wheel-ground propulsion, and articulated working
  assemblies observable in Genesis before policy integration.
- Match the known four-wheel silhouette and current wheeled hardware direction.
- Use the smallest credible drive model that can translate, curve, stop, contact
  terrain, and expose physical failure rather than moving a hidden base.
- Preserve stable URDF link/joint names and simulator-neutral runtime contracts.
- Avoid blocking P0 on production CAD, firmware, calibrated tyres, or a second
  robot-description framework.
- Represent visible and compliant brush contact without paying per-bristle
  rigid-body, constraint, collision, or rendering cost.

## Considered Options

### Option 1: Free-Base Kinematic Injection

Continue setting chassis linear/angular velocity or pose directly while fixed
wheel meshes follow visually. This is simple and useful for isolated adapter
fixtures, but it cannot establish wheel-ground propulsion, support, slip,
terrain interaction, stopping, or collision response. It is the failed
baseline, not a qualifying robot model.

### Option 2: Four-Wheel Differential/Skid-Steer URDF

Give all four wheels collision and inertia, connect them with continuous
revolute joints, and command equal angular velocity to each side. Differential
side speeds produce straight and curved travel through rigid contact. This
matches the available four-wheel reference without inventing steering linkage.
Its lateral scrub and slip are idealized and must not be presented as calibrated
tyre behavior.

### Option 3: Ackermann Steering

Add front steering joints plus driven wheels. This can reduce lateral scrub and
represent car-like motion, but the reference does not define steering geometry
or actuators. It adds an ungrounded mechanism and controller before the simpler
contact-driven option has been tested.

### Option 4: Hidden Driven Collision Body

Drive a concealed cylinder, sphere, or planar joint while decorative wheels
follow. This may be numerically easier, but the physical cause of motion no
longer matches the visible model and wheel/terrain evidence becomes misleading.

### Brush Option 1: Rigid Or Visual-Only Block

Keep a rigid rectangular head and treat brush contact as a flag. This is cheap,
but it cannot visibly or mechanically represent brush compression, keeps the
current placeholder failure, and can let the rigid carrier appear to clean or
strike glass.

### Brush Option 2: Individual Bristles

Create many rigid rods, soft strands, or constrained particles. This resembles
physical bristles but multiplies contacts, constraints, geometry, and solver
work. P0 lacks material measurements that would make the added detail useful.

### Brush Option 3: One Coarse PBD Elastic Volume

Keep a rigid backing, render a low-polygon tufted/bristle surface, and use one
coarse PBD elastic volume for compliant contact. Attach only its backing-layer
particles to the rigid head. This exposes compression/recovery and protects the
carrier/pane boundary with a bounded particle and compute cost.

## Decision

Keep URDF as the canonical P0 robot description under Decision 0001. Build one
free articulated rigid-body entity with:

- four visible, collidable, inertial wheels on continuous revolute joints;
- left-side and right-side wheel pairs controlled as a four-wheel
  differential/skid-steer drive;
- a collision-bearing chassis and working yaw, elevation, extension,
  stabilizer, and elevated-camera joints;
- a rigid cleaning-head backing with a visibly tufted low-polygon working face
  and one coarse PBD elastic contact volume whose backing particles follow the
  `cleaning_head` link;
- visible geometry for the complete named assembly and separate conservative
  collision primitives where visual detail is unsuitable for contact; and
- stable semantic names resolved only inside the Genesis adapter.

P0 requires forward/reverse travel, forward left/right curves, and stopping.
It does not require or claim zero-radius turning. After reset and initial
placement, accepted movement may use only wheel and articulation controller
targets; direct free-base or final joint-state assignment remains a fixture
tool.

Before runtime integration, prove the complete model through minimal direct
Genesis demonstrations. Use Genesis's joint controllers and rigid contact
rather than implementing a custom physics or control framework. Only after the
direct drive and articulation demonstrations pass may the existing runtime
commands be bound to them.

The mast elevation angle remains the independent P0 generalized coordinate.
The visible actuator must follow it coherently, but the URDF is not required to
model a calibrated closed mechanical loop, actuator stroke-to-angle mapping, or
load transfer.

### Deferred Major Decision: Elastic Telescopic Mast

The carbon-fiber pole is elastic, especially near full extension. Gravity,
cleaning-head mass, brush contact, hose drag, and lateral/wind load can change
head position and stability materially. The rigid R1 links represent 3D
geometry, collision roles, mass placeholders, and articulation only; they do
not qualify extended-mast mechanics.

This decision does not choose a one-dimensional beam/FEM model, compliant
rigid segments, a Genesis-native deformable body, tube wall thickness, laminate
properties, damping, or load bounds. Those choices affect solver stability,
collision/contact following, runtime observations, deterministic safety, and
policy inputs, so they belong to the separate
[elastic-mast mechanics task](../development/tasks/p0-genesis-elastic-mast.md)
and a follow-up decision record. Until that task passes, R1 renders must not be
used as elastic-deflection, full-reach stability, alignment, brush-contact, or
sim-to-real evidence.

The compliant brush is a separate Genesis entity because URDF describes the
rigid articulated assembly. In `soft_contact` mode it uses the pinned default
rigid-PBD coupling and rigid-link attachment API; in `visual_only` mode drive
and navigation workloads may omit the soft entity while retaining the visible
brush surface. Only `soft_contact` may supply cleaning-contact evidence. The
initial limit is one brush entity and at most 500 particles per robot. R4 owns
measured compression/recovery and step-time/memory acceptance; it does not
claim calibrated bristle force, dirt removal, streaking, or cleaning quality.

## Consequences

### Positive

- Navigation and terrain results come from the visible robot's wheel contacts.
- The hard Genesis dynamics problem is isolated before runtime and policy code.
- One canonical articulated model serves rendering, collision, control, and
  semantic mapping.
- A single coarse soft volume makes brush compliance observable without a
  per-bristle dynamics model.
- The abstraction is explicit enough for coding agents to implement without an
  open-ended drivetrain research phase.

### Negative Or Cost

- Four-wheel skid steering may require careful contact, friction, inertia,
  effort, damping, gain, timestep, and initial-pose tuning on Genesis CPU.
- Lateral tyre scrub and turning radius are simulation abstractions, not physical
  predictions.
- Source geometry and mass data are incomplete, so several visible details and
  inertias remain labelled P0 estimates.
- The independent elevation coordinate cannot reproduce a true two-ended
  linear-actuator loop without a later mechanism model.
- Activating the PBD solver/coupler adds fixed and per-particle CPU/memory cost,
  so cleaning-capable and navigation-only modes must be explicit and measured.

### Follow-Up Work

- Implement and visually accept `M3-R1/R1` before drive-controller work.
- Pass direct Genesis `R2` wheel motion and `R3` articulation before runtime
  binding.
- Pass the direct `R4` brush contact and compute budget before runtime binding.
- Preserve measured controller/contact parameters with the accepted robot
  description revision.
- Replace estimates with drawing/BOM/calibration data only during the owning P2
  physical and sim-to-real work.

## Validation And Revisit Trigger

This decision is validated only when the complete model passes the numeric and
visual `R1`-`R4` acceptance criteria in the
[M3-R1 task](../development/tasks/p0-genesis-robot-mobility.md). Loading the
URDF, resolving names, rendering a still, or accepting a command is
insufficient.

Revisit the drive selection if a focused direct Genesis reproducer shows that
the four-wheel model cannot achieve stable bounded forward/reverse/curved motion
after joint axes, geometry, inertia, contact/friction, gains, effort bounds,
timestep, and initial pose have been evaluated. A replacement must preserve the
rule that accepted motion arises from the represented mechanism and contact; it
cannot quietly reintroduce free-base or hidden-body movement.

Revisit the brush selection if the smallest coarse PBD configuration cannot
meet both the R4 contact/recovery criteria and its CPU/memory budget. Compare a
coarse FEM volume or explicitly bounded rigid compliance only from that measured
failure; do not default to finer particles or individual bristles.
