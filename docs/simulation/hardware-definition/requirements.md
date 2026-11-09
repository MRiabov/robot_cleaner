# Hardware definition requirements

## Outcome

One versioned articulated robot that the simulator creates and moves: a chassis
with two driven wheels and a swivelling front pair, a mast with yaw, elevation,
and extension, a cleaning
head carrying a compliant brush, two front outriggers, four named camera frames,
and a mast that bends passively under load and recovers.

Its measured motion is what makes a P0 job a robot job. An accepted actuator
command, an advanced clock, a coloured box, a decorative wheel, or a final joint
value is not the robot doing anything.

## Requirements

The product requirements bind. This table says what the simulation must
represent, and which product requirement each row answers.

| What must be true | Product requirement |
| --- | --- |
| The simulator creates one articulated 3D robot with the chassis, four wheel, tyre, and hub assemblies, a mast yaw base, a trunnion and elevation mechanism, nested telescopic sections, a cleaning head with a brush, two front outriggers with feet, and front, rear, elevated, and cleaning-head camera roles. A box chassis, fixed decorative wheels, invisible support proxies, or semantic names without geometry do not count. | `ROB-001` |
| Every part that propels, supports, contacts, collides with, or constrains the robot has an inspectable collision representation and the joint and inertia data its claim needs. A purely visual part is identified as such and supplies no collision, clearance, support, or motion result. | `ROB-002` |
| Accepted chassis motion is caused by bounded wheel-joint actuation through wheel-ground contact after reset. Forward and reverse travel, curved left and right travel, stopping, wheel contact, body attitude, and collision outcome are measured from the simulator. | `ROB-003`, `MOB-017` |
| Outrigger deployment and mast yaw, elevation, extension, and retraction progress over many simulator steps under bounded joint control, while the assembly stays connected, collision-coherent, and stable. Setting the final joint value initializes a fixture and demonstrates nothing. | `ROB-004`, `ARM-012` |
| A deployed outrigger holds the mast's support load through a lock, not through its actuator: a load above the actuator's force ceiling leaves the joint at its applied support pose, the foot still reports the load, and the `0.24 m` deployment interlock stays satisfied. | `ROB-004`, `ARM-012` |
| An extended mast bends passively and measurably under versioned gravity, head, brush-contact, hose, and lateral loads, and recovers with damped behaviour. The representation has its own mechanics decision and a recorded load envelope. | `ARM-013` |
| The cleaning head contains a visible brush and exactly one bounded compliant contact bed attached to the rigid head, with measurable compression, an engaged width, and recovery inside a declared tuft, step-time, and memory budget. The tips lie on a convex bed, so the load stays normal to a pane across the working elevation band; individual bristles are not simulated and one compliant cluster stands for a tuft. | `ROB-006` |
| The description exposes four camera roles as named frames — `front_drive`, `rear_drive`, `elevated_context`, and `cleaning_head` — each attached to a named robot link with a modelled lens position. | `ROB-001` |
| Every accepted description or controller revision receives a review of the created geometry and of its motion: exterior views at known scale, semantic and collision passes, minimum, middle, and maximum articulation poses, and start, intermediate, and stop frames. A revision change invalidates the earlier review. | `ROB-005` |
| The published interface is stable semantic identifiers for actuators, sensors, links, joints, and cameras. A backend index, tensor, or class never crosses it. | none; simulation contract |
| One versioned parameter set governs the wheel drive, the articulation controllers, the brush, and the elastic mast. A measurement binds to those revisions, and a second, separately tuned copy of any mechanism is refused. | none; simulation contract |
| A halt — stop, pause, fault, or emergency stop — leaves the wheels at zero target and the articulated axes held at their measured pose. Chassis drive and mast operation never actuate at the same time. | `ARM-011`, `MOB-009` (P2 requirements, prepared here) |

The mast section and the load envelope the last two rows depend on are versioned
parameter sets; their values are in [data-models](data-models.md#models).

## Acceptance

The envelope below is what an accepted mechanism must show. Each scenario names
the product requirement it proves.

### Wheel-driven travel

Given the robot reset on a flat collision-bearing plane and the declared initial
joint values, when the runtime sends a `0.20 m/s` forward target for `2.0 s`,
then the measured forward displacement is between `0.25 m` and `0.55 m`, lateral
drift is below `0.05 m`, absolute heading error is below `0.10 rad`, at least
three wheels keep ground contact throughout, every driven wheel reports contact,
and the chassis reports none.

The reverse case produces negative displacement within 25% of the forward
magnitude with the same drift and heading bounds. `0.15 m/s` with `+0.30 rad/s`
and with `-0.30 rad/s` each produce the matching yaw sign, at least `1.4 rad`
of heading change within `5.0 s` on the declared ground, and at least `0.15 m`
of planar travel.

The simulated drive is rear-driven with passive front casters
([ADR 06](ADR.md#06-the-simulated-drive-is-differential-with-a-swivelling-front-pair)),
so the front caster's residual lateral force sets this bound. The rounded tread
contact measures `1.479 rad` at the case's seed and parameters, above the
accepted `1.4 rad` and below the product's `90` degrees in `5.0 s`.

Proves `ROB-003` and `MOB-017`.

### Stopping

Given a robot travelling at a steady target, when the wheel targets become zero,
then planar speed falls below `0.02 m/s` within `1.0 s`, further travel stays
below `0.10 m`, roll and pitch stay within `10` degrees, and settled body height
stays within `0.03 m` of its post-settle reference.

Proves `ROB-003`.

### Articulation

Given the chassis stopped and both outriggers deployed, when yaw, elevation, and
extension are commanded, then each axis produces at least 20 monotonically
progressing non-terminal samples before it reaches its target, lands within
`0.01 rad` or `0.01 m`, stays inside its joint limit, and settles below its
declared residual speed. Extension spends the topmost joint's `1.25 m` before
the next joint moves, and no section passes its own stop
([ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)).

Through that sequence roll and pitch stay within `5` degrees and base drift
stays below `0.02 m`. These are controller checks, not a physical stability
claim.

Proves `ROB-004` and `ARM-012`.

### Brush contact

Given the cleaning head approaching a fixed pane along the pane normal, when it
presses in, holds, and retreats, then the engaged tips compress between
`0.002 m` and `0.020 m` along the local bed normal, the rigid carrier keeps at
least `0.002 m` clearance, no part passes through the pane, the hold stays
attached and finite, and the exposed bed returns within `0.002 m` of its rest
position within `1.0 s`. A run reports the engaged width beside the compression:
`2√(2Rδ)`, which is `0.045` to `0.143 m` across the acceptance range at the
`0.127 m` tip radius. The compression of a tuft is its own slide displacement,
so a bed that touches on an edge reports edge compression rather than a
whole-face average.

Proves `ROB-006`.

### Passive mast bending

Given the robot at full reach, when it settles under gravity and then takes the
named brush, hose, and lateral load, then the head deflects in both transverse
axes, the static response stays within 20% of the stepped-beam reference,
curvature and deflection stay inside the recorded bounds, and the head recovers
within `0.010 m` and `0.010 m/s` of its gravity equilibrium in the recorded
recovery time.

Proves `ARM-013`.

### The failure that matters: motion that is not caused by the mechanism

Given a candidate trajectory, when it reaches a joint value or a body pose by
assigning the endpoint or writing the free base instead of actuating the
mechanism, then no accepted motion is recorded. An endpoint assignment produces
no progressive samples and fails the articulation scenario; a free-base write
fails the instrumented guard that refuses any post-reset pose, velocity, or
joint-position setter.

Proves `ROB-003`, `ROB-004`, and `ROB-006` from the other side: the mechanism,
not the stored result, has to produce the motion.

A `visual_only` brush may carry a navigation run, and it can never satisfy a
brush-contact, pane-cleaning, or job-completion check.

## Out of scope

- Production CAD parity, part drawings, fasteners, internal electronics, and
  exact cable or hose routing.
- Suspension, tyre deformation, calibrated friction and slip, backlash, and
  system identification.
- Motor sizing, firmware, encoders, board packaging, and hardware-in-the-loop.
- Composite laminate design, fatigue, destructive testing, and supplier
  selection.
- Individual-bristle physics, fluid flow, dirt removal, streak quality, and any
  claim about real cleaning.
- Formal sim-to-real validation and physical readiness.
