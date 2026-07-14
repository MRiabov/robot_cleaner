# 0006: Use An Articulated URDF And Four-Wheel Differential Drive For P0

Status: Accepted
Date: 2026-07-14
Owner: Maksym Riabov
Related requirements: `ROB-001` through `ROB-005`, `MOB-017`, `ARM-012`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: TBD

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

## Decision Drivers

- Make the robot itself, wheel-ground propulsion, and articulated working
  assemblies observable in Genesis before policy integration.
- Match the known four-wheel silhouette and current wheeled hardware direction.
- Use the smallest credible drive model that can translate, curve, stop, contact
  terrain, and expose physical failure rather than moving a hidden base.
- Preserve stable URDF link/joint names and simulator-neutral runtime contracts.
- Avoid blocking P0 on production CAD, firmware, calibrated tyres, or a second
  robot-description framework.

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

## Decision

Keep URDF as the canonical P0 robot description under Decision 0001. Build one
free articulated rigid-body entity with:

- four visible, collidable, inertial wheels on continuous revolute joints;
- left-side and right-side wheel pairs controlled as a four-wheel
  differential/skid-steer drive;
- a collision-bearing chassis and working yaw, elevation, extension,
  stabilizer, and elevated-camera joints;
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

## Consequences

### Positive

- Navigation and terrain results come from the visible robot's wheel contacts.
- The hard Genesis dynamics problem is isolated before runtime and policy code.
- One canonical articulated model serves rendering, collision, control, and
  semantic mapping.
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

### Follow-Up Work

- Implement and visually accept `M3-R1/R1` before drive-controller work.
- Pass direct Genesis `R2` wheel motion and `R3` articulation before runtime
  binding.
- Preserve measured controller/contact parameters with the accepted robot
  description revision.
- Replace estimates with drawing/BOM/calibration data only during the owning P2
  physical and sim-to-real work.

## Validation And Revisit Trigger

This decision is validated only when the complete model passes the numeric and
visual `R1`-`R3` acceptance criteria in the
[M3-R1 task](../development/tasks/p0-genesis-robot-mobility.md). Loading the
URDF, resolving names, rendering a still, or accepting a command is
insufficient.

Revisit the drive selection if a focused direct Genesis reproducer shows that
the four-wheel model cannot achieve stable bounded forward/reverse/curved motion
after joint axes, geometry, inertia, contact/friction, gains, effort bounds,
timestep, and initial pose have been evaluated. A replacement must preserve the
rule that accepted motion arises from the represented mechanism and contact; it
cannot quietly reintroduce free-base or hidden-body movement.
