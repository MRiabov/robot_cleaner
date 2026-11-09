# Hardware definition architecture

How one URDF becomes a moving mechanism: the link and joint chain, the drive
conversion, the mast's coordinates and its passive bending, the brush, the
outriggers, the camera frames, and how a bounded actuator command reaches them.

## Context

The robot is one free articulated body, described once in `p0_robot.urdf`
([hardware-definition ADR 01](ADR.md#01-the-robot-is-described-in-urdf)). Every
part that propels, supports, contacts, collides with, or constrains the robot
has geometry, collision shape, joints, and inertia; the lens detail and the
elevation actuator depiction are visual-only and labelled as such. Visual detail
may be finer than the collision shape. The description carries both, and a
rendered frame draws one geometry per part: a part whose contact shape is the
part itself carries one geometry that both draws and collides, and the backend
reads contact from the geometry it draws
([the MuJoCo backend](../backend-mujoco.md)). The mast sections, every camera
housing, and the cleaning-head camera's two support rods are rigid parts, so
each carries the geometry it collides with; a camera's housing, not its `9 mm`
lens, is that geometry. The cleaning-head camera is set back from the mast's
forward edge, so the brush and the head meet the property first
([hardware ADR 19](../../hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)).
The head follows the same rule: the `0.0508 m` carrier the backend builds is the
mesh a frame draws and the mesh the solver touches, and the tuft spheres in
front of it are the compliant contact. A part draws a second geometry only for
visible detail that cannot be a contact shape. A collision shape that no part
carries — a tuft's contact sphere, the elevation stop pair — is a solver device,
and the backend keeps it out of every rendered frame.

Coordinates are metres, seconds, radians, newtons, and kilograms. Robot `+X` is
forward, `+Y` is left, and `+Z` is up; positive chassis yaw is counter-clockwise
about `+Z` seen from above.

URDF is a tree, and the mast elevation is physically driven by a two-ended
linear actuator, which is a closed loop. The description therefore keeps
`mast_elevation` as the independent revolute coordinate and treats the actuator
body and rod as a coherent visual depiction with no collision shape and no
calibrated stroke-to-angle mapping. Giving that depiction collision produces
contact between two pieces of the same mechanism, which is a false force.

## Flow

**The chassis and the drive.** The chassis is `0.75 m` by `0.40 m` by `0.15 m`.
Four wheels sit outside the shell, each with its own collision cylinder,
inertia, and hub. The rear pair turns on continuous revolute joints about the
axle (`+Y`) and is driven as a left and a right wheel. The front pair swivels on
a vertical revolute at its mount and is not driven, so the chassis turns without
dragging its tyres sideways
([hardware-definition ADR 06](ADR.md#06-the-simulated-drive-is-differential-with-a-swivelling-front-pair)).
The swivel sits `0.04 m` ahead of the wheel axle, so the contact self-aligns
with travel, and the joint carries damping against shimmy. The front pair sits
on a `0.63 m` track against the rear pair's `0.55 m`, so the swinging tyre
clears the chassis side at every steering angle. The MuJoCo build gives each
wheel a rounded tread contact; a flat cylinder touches along a line across the
tyre, and that line scrubs a resisting yaw moment when the chassis turns.

A runtime drive actuator command carries a forward speed `v` and a yaw rate `w`.
With wheel radius `r`, left and right ground-contact centre spacing `t`, the
wheel targets are `left = (v - w*t/2)/r` and `right = (v + w*t/2)/r`; equal
targets drive straight, differential targets curve. The backend owns any
per-joint sign change, so the actuator command is in semantic units and the
URDF's axis directions stay a backend detail. Curves are required; zero-radius
turning is not claimed.

After reset, wheel targets and rigid contact are the only causes of chassis
displacement and heading change. A free-base pose or velocity write, or a hidden
driven body, may exist as a named test fixture and never counts as motion.

**The mast chain.** `mast_yaw` is a revolute joint from the chassis to
`mast_yaw_base`, about `+Z`, offset `0.15 m` behind the chassis centre, with a
`0.19 m` turntable. It represents the output axis of an enclosed servo, so no
separate exterior servo body exists and the whole upper assembly turns with it.

Above it sits the trunnion, then `mast_elevation` — a revolute joint about `+Y`
with a `0.18 m` pivot height — then the boom and the four telescopic sections.
Each telescopic section is `1.45 m` long and travels `1.25 m`, leaving `0.20 m`
of overlap at full extension. A section's body origin is the top of its own
tube, so the tube hangs below the origin and the joint that carries the next
section sits exactly where this one exits. The head sits on the last tube's top,
which gives `1.50 m` contracted and `6.50 m` fully extended reach. The exit is
the datum on purpose: the emerging tube's axis passes through the exit point at
every extension, so a loaded mast steps in width at the collar and never steps
sideways. One semantic
extension coordinate, `0..5 m`, drives the four extension joints in sequence:
the topmost, thinnest, lightest section takes the first `1.25 m` before the
section below it moves, and so on down, so the runtime and the policy still see
one number where the machine has one degree of freedom
([hardware ADR 11](../../hardware/ADR.md#11-the-mast-extends-sequentially),
[ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)).

Mobility uses a contracted, parked pose: yaw zero, elevation at the `0.26 rad`
(`75` degrees above the ground) mobility pose, extension zero, outriggers and
elevated camera retracted. A wheel target is refused while the measured assembly
is outside that pose. The joint stops are `0.18` to `1.047 rad`, the working
elevation band, and each end is a structural stop with a hardened joint limit
and a contact pair on the trunnion
([hardware ADR 15](../../hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band)).

**Passive bending.** Five fixed stations sit in the mast chain, each carrying
two orthogonal revolute axes (`+Y` then `+X`), giving ten passive coordinates
that never change with extension. The four upper stations sit at the exit of the
tube below, and their slide hangs under them; the lowest sits at the trunnion.
Each station is bounded by the clearance of the overlap it has at that moment:
`asin(clearance / overlap)`, which is `0.30` to `0.40°` when the sections are
stacked together and `2.15°` at full extension. The bound is what stops a
section leaning through the wall of the tube below; before it, the same
`0.20 rad` limit let a bent mast push a section `100 mm` out of its neighbour
([hardware-definition ADR 03](ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)).
Stiffness is `EI/h` from the overlap-aware tube section, damping is
`2ζ√(k·J)` from the represented downstream inertia, and `ζ = 0.70`. The topology
is fixed on purpose: changing extension updates passive parameters, and it never
rebuilds the scene, swaps robots, or assigns an elastic coordinate.

**The cleaning head and the brush.** The head is a rigid link whose cleaning
face points along the front-elevation normal. It carries a visible brush: the
solid `0.0508 m` plastic quarter-cylinder carrier and one
visible bristle lattice on each of the tufts, out to the `0.127 m` tip envelope.
The tufts are one coarse compliant bed whose backing layer is attached to the
head; each tuft has its own slide and its cluster moves with it, so the exposed
bed compresses and recovers visibly. The carrier is a rigid part, so it carries
the geometry it collides with. The cleaning-head camera is fixed to the mast on
two rods behind the head at its bottom edge, set back from its forward edge, and
looks forward at the brush face
([hardware ADR 19](../../hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge));
its housing and its two rods are the geometry it collides with, and the head no
longer carries it. The tufts
carry the compliant contact: their contact spheres are solver devices
and no rendered frame draws them, and the bed envelope they lie on is the
geometry a reviewer watches. Two capability modes are recorded with a run:
`visual_only` creates no tuft bed and may carry navigation, and `soft_contact`
creates it and is the only mode that can supply brush contact or pane cleaning.
The carrier is drawn in both modes, because it is part of the head a reviewer is
looking at.

**The outriggers.** Two prismatic legs leave the chassis at `+0.30 m` forward,
`±0.13 m` lateral, angled `0.305 rad` downward and `45` degrees outward, with
`0.30 m` of travel and a `0.06 m` foot. Retracted, both legs and feet stay
inside the chassis shell; deployed, the feet reach the ground ahead of the wheel
contact line and widen the support polygon. The support pose is a bounded
target, not the travel limit, so the leg presses into the ground instead of
running out of stroke. A deployed leg locks: the screw is self-locking and a
spring-applied brake holds it, so the support load passes through the lock and
not through the position actuator. The actuator's force ceiling is a deployment
ceiling, and the foot contact still measures the support load the runtime reads
([ADR 09](ADR.md#09-the-simulated-outrigger-locks-when-deployed)).

**The camera frames.** Four named roles — `front_drive`, `rear_drive`,
`elevated_context`, and `cleaning_head` — are fixed links with modelled lens
positions. Each camera is the lens its link draws: the sensor sits on the lens's
outer face, looks along the lens axis, and takes the housing's `+Z` as up, so a
frame rendered from a modelled camera never contains that camera's own housing
([ADR 11](ADR.md#11-a-camera-is-the-lens-its-housing-draws)). Every housing and
the two rods that carry the cleaning-head camera are contact shapes; only the
lens is visual-only, because it stands proud of a housing that already collides.
The rear camera is rotated to face backwards; the elevated camera rides a
`0.25 m` prismatic extension so it can see over the head. The `cleaning_head`
camera's link is
fixed to the mast on two rods behind the head at its bottom edge, set back from
its forward edge, and looks forward at the brush face
([hardware ADR 19](../../hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)).
Its simulated lens has a `120°` vertical field of view, the pinhole
approximation of the fisheye.

**Commands and measurement.** A bounded actuator command becomes persisted
controller targets that survive across steps until they are replaced or halted.
Yaw, elevation, extension, and the outrigger pair each declare a limit, a target
rate, position and velocity gains, a force ceiling, an arrival tolerance, a
residual-speed bound, a hard-limit margin, and a simulation-time timeout. An
actuator command that returns has not finished: arrival is read from measured
position and residual speed, and a timeout is a fault. Every measurement leaves
the backend as a semantic actuator or sensor id.

## Failure behaviour

- A target outside a joint limit is refused with `JOINT_LIMIT` before the
  mechanism moves, and the refusal carries the semantic actuator id and the
  limit.
- A wheel target above the declared speed bound is refused with `ACTUATOR_LIMIT`
  and leaves the wheel targets at zero, so a refused actuator command cannot
  coast.
- A drive target while the mast, outriggers, or elevated camera are outside the
  parked pose is refused, and a mast target while the chassis is still moving is
  refused: chassis drive and mast operation never actuate together.
- A stop, pause, freshness-bound expiry, fault, or emergency stop sends zero
  wheel targets and holds the articulated axes at their measured pose. Elastic
  coordinates keep evolving, because freezing them would represent a different
  machine.
- A non-finite elastic value is an immediate fault. Excessive deflection is
  confirmed over `0.25` simulated seconds before it latches, so a bounded
  deployment overshoot can damp instead of latching a fault.
- A missing, non-finite, excessive, or non-recovering mast value makes the head
  reading invalid, and an invalid head cannot count as contact, alignment, or
  cleaning.
- A brush that loses contact, exceeds its force transient, or fails to recover
  within its bound produces a fault rather than a smaller success.
