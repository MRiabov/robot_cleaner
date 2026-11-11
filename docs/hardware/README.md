# Hardware

The physical machine: what it is built from, what moves, how much it weighs, and
what the ground and the wind do to it.

## What this is

Hardware is a cross-cutting area, not an epic. It owns the machine the product
sells: the chassis, the water system, the mast, the cleaning head, the camera
set, the electronics, the power, the support legs, the transport envelope, and
the physical limits those add up to.

It sets out physical facts and constraints that other areas consume:

| Consumer | What it takes from here |
| --- | --- |
| `simulation/hardware-definition/` | the machine's geometry, degrees of freedom, mass cases, and joint limits, which it describes in URDF and checks in simulation |
| `runtime/features/stability/` | the support polygon, load cases, wind load, and mass parameters the stability check evaluates |
| `runtime/features/command-authorization/` | the physical modes and interlocks that reject an actuator command |
| `policy/` | the reach, stand-off, water supply, and camera set the job is planned against |
| `prd.md` | the requirement rows this area satisfies, chiefly `PHY-*`, `PWR-*`, `ARM-*`, `CLN-*`, and `MOB-*` |

Hardware does not own the robot's simulated description, the stability check,
the actuator command path, or the firmware. The first two belong to
`simulation/hardware-definition/` and `runtime/features/stability/`, the
actuator command path is the runtime's, and the firmware is P2 production work
that this area constrains but does not design.

Everything here is P2. The assembled machine does not exist, so a number in
these documents is a design target, a manufacturer quote, or static arithmetic
from provisional point masses. [Development context](../development-context.md)
holds the table of what is assumed rather than measured, and this area never
repeats it.

### Where a number comes from

A value is written with its source in the same sentence or the same table: a
product requirement, a supplier quote, a concept study, or a named machine and
seed. A figure with no source is a target, and it says so. The images under
`images/` are design drafts that show packaging intent; they are not
measurements of a built machine.

## Read next

- [Architecture](architecture.md): the chassis, water, cameras, electronics,
  power, mass, transport, and the build order.
- [Mechanism](mechanism.md): yaw, elevation, extension, the cleaning head, and
  the mast architecture decision.
- [Brush pose](brush-pose.md): the optical channel that measures where the
  cleaning head is and how far the mast has bent.
- [Sensors](sensors.md): every camera, inertial unit, pose marker, load and
  actuator sensor the machine carries, and what each one is spent by.
- [Stability](stability.md): the movement modes and interlocks, support legs,
  wind, the mass and stability calculation, and self-righting.
- [Research](research/README.md): the design studies, the sources they weigh,
  and the numbers they reproduce.
- [Research: adhesion cleaning head](research/adhesion-cleaning-head/README.md):
  whether the head can hold itself to the pane, the degrees of freedom the
  cleaning motion needs, and the contact loop.
- [Policy research: frame detection at close range](../policy/research/adhesion-head-perception/README.md):
  the perception half of the adhesion question.
- [Research: base packaging and mass](research/computation/base-internal-mass-layout/README.md):
  the base arrangement, with its reproducible geometry and drawings.
- [Research: mast reach limits](research/computation/mast-reach-limits/README.md):
  the working elevation band, the stroke allowed at each angle, and the glass
  height at each stand-off.
- [Decisions](ADR.md): the choices this area has already made.
