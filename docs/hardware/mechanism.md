# Mechanism

The part of the machine that reaches a pane: the yaw base, the elevation
mechanism, the telescopic mast, and the cleaning head. Together they turn a
position on the ground into a brush held against glass several metres up.

The chassis that carries them is in [architecture](architecture.md). The loads
the extended mast imposes, and the interlocks that stop it moving at the wrong
moment, are in [stability](stability.md). The choices behind this mechanism are
in [the decisions](ADR.md).

## The mast

The mast is an articulated telescopic column with three degrees of freedom. The
separation is deliberate: each axis answers one question, so the control problem
stays understandable.

| Axis | Question it answers | Mechanism |
| --- | --- | --- |
| Yaw | which direction the mast faces, and which pane it is aimed at | powered horizontal base under the turntable |
| Elevation | how high the head sits and how it approaches the glass | linear actuator or lead screw setting mast pitch |
| Extension | how far the head reaches | telescopic stages inside the mast |

Yaw sweeps laterally and selects a window from a fixed base position. Elevation
places the head vertically and sets the approach to the front elevation.
Extension supplies reach and working height without making the machine long in
transport. All three move slowly and predictably near glass: this is a contact
tool, not a pointing device.

A fourth motion is the cleaning head's own compliance, which absorbs small
positioning error rather than adding a fourth powered axis.

## Yaw

The yaw joint is the powered horizontal base that carries the trunnion,
elevation mechanism, mast, and cleaning head as one upper assembly. A servo
under the turntable drives it about the vertical axis; the servo itself is
inside the chassis housing and is not exterior geometry.

The turret turns that whole upper assembly as one body, and the trunnion is not
on the axis it turns about. On the built mechanism the elevation pivot stands
`0.139 m` from that axis, so a yaw carries the pivot around a circle instead of
leaving it where it was: a description that holds the pivot still misses the
measured brush by `21.7 mm` at the `0.18 rad` a cleaning stile sits at,
`26.4 mm` at `0.22 rad`, and `59.4 mm` at `0.5 rad` ([the mast-kinematics
derivation](../../scripts/numeric-derivation/hardware/mechanism/derive.py)). A
yaw is therefore a rotation of the head about the turret, not a change of facing
about a pivot that stays put, and any description of where the brush is has to
carry the offset
([simulation hardware-definition ADR 12](../simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret)).

The yaw joint needs high torque at low speed, absolute or homed position
feedback, mechanical hard stops or a software-defined safe range, cable and hose
routing that cannot wind up destructively, and an emergency stop that removes
drive torque or commands a safe brake.

The inherited draft quotes `40 N·m` minimum torque and `80 N·m` continuous
upward load torque, with a rotation speed of `0.65 RPM`. Those are first-pass
sizing references, not requirements. They have to be checked against the full
mast length, the complete cleaning-head mass, hose mass and drag, brush contact
force, wind load, dynamic motion, inclined ground, and tank fill. The yaw drive
is also the most concentrated heat source in the base, because it is enclosed
under the turntable and may hold torque for long periods; it needs a conductive
path up into the turntable and an external heat spreader before it is selected.

## Elevation

The elevation mechanism changes the mast's pitch. It is a nut-and-bolt
(lead-screw) linear actuator between two swivels, one on the chassis and one on
the mast, mounted near the rotating base. It raises and lowers the water-fed
mast by rotating it, not by extending its sections. The swivels keep the
actuator aligned as the mast turns, the nut travels the screw, and the pitch
load is carried in line by the actuator. A trapezoidal screw whose lead angle is
below the friction angle is self-locking, so it holds the mast on power loss
without a brake.

![Mast angle guidance draft](images/mast-angle-guidance-draft.png)

The earlier CAD draft shows the mast mounted at an angle from the chassis with a
guidance and actuation linkage near its base. That linkage is the elevation
mechanism. The lead screw is not the extension system.

The working elevation band is `30°` to `80°` above the ground, and `75°` is the
mobility pose. Both ends follow from how a pane is worked. A ground-floor pane
is worked with the mast contracted, and rinse water running down the glass
cleans the lowest strip, so the bottom is the sill angle of the contracted mast:
about `30°` with the robot `0.8 m` from the wall. The top is the closest
stand-off with the full mast, which is `80°`, and it also stops short of
vertical because an extension presses the brush into the glass by `cos θ` —
nothing at `90°` — and a vertical mast has no gravity bias against lateral wind.
[The reach study](research/mast-reach-limits/README.md) derives both ends, the
stroke allowed at each angle, and the glass reachable at each stand-off.

The stop at each end of the working elevation band is a rated structural part,
not the thread: a collar at the end of the threaded length that transfers into
the actuator housing, or a lug on the mast bracket that reacts into the chassis.
The screw and swivel geometry put the nut's travel between those stops, so the
ends of the stroke are the ends of the working elevation band, `30°` and `80°`
above the ground. The stop angle is fixed in joint space by the bracket and the
chassis, so swivel wear and assembly tolerance do not move it. That is why the
machine has no stowed-upright pose at `90°` and no travel below the working
elevation band. The mobility pose is `75°`, inside the working elevation band,
and an actuator command, a fault, or a person cannot drive the mast past either
end because the stop is in the load path
([ADR 15](ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band)).

The load is not monotonic across the working elevation band. The gravity moment
falls as `cos θ`, but the wind moment about the elevation joint is the wind
force times the height above the pivot, which rises with `sin θ` and peaks at
`80°`. The actuator force is that joint moment divided by the perpendicular
distance from the pivot to the screw axis, and the distance can be smallest at
the top of the working elevation band. The actuator and the top stop are
therefore sized at `80°` with the full mast and the wind case, not at `30°` with
gravity alone. A `10 m/s` wind on the full mast is about `68 N·m` at the joint,
against the `100 N·m` the P0 joint allows.

A longer stroke could take the mast toward `90°`, subject to linkage travel,
load, end stops, and near-singularity behaviour, but the brush would then sit
above the pivot and could reach no wall the chassis does not touch first. The
working elevation band stops at `80°`.

The drive is sized for the gravity moment plus a bounded brush press, and its
declared ceiling is `100 N·m`
([the articulation parameters](../simulation/hardware-definition/data-models.md#articulationparameters)).
The gravity moment alone reached `58 N·m` in the measured run at `0.82 rad` and
saturates the servo before the mast is fully extended, so the press the brush
may apply falls as the mast extends. Raising the ceiling is not the repair, and
it is not mainly a cost question either: a lead screw buys force with lead, so
more press means a finer screw and less travel per turn, trading the
`0.20 rad/s` rate and the stroke time for force. The press-versus-reach envelope
is measured on the built mechanism and recorded beside the articulation
parameters.

The elevation mechanism needs position feedback, limit switches or hard end-stop
detection, current or load sensing, a linkage sized for the `80°` wind case,
low-speed controllability near glass, and fail-safe behaviour on power loss. An
actuator command past the stop stalls the motor, so current or limit detection
protects the drive even though the stop bounds the pose. The screw is exposed to
water, grit, and cleaning chemicals, so it needs a bellows, a wiper, and a
drain; a trapezoidal screw tolerates that and self-locks, where a ball screw
does neither. It behaves as a lever, so the first prototype uses conservative
speed and current limits: software must not be able to request a fast
uncontrolled swing near a window.

The angle is a stability trade, not a preference. For a mass at distance `r`
along a mast at angle `theta`, the forward offset is about `r·cos(theta)` and
the height about `r·sin(theta)`. Moving toward `90°` cuts forward gravity moment
and raises the mass; a forward `75°` pose lowers it slightly and adds a forward
offset. [Stability](stability.md) compares pitch margin, roll margin across a
slope, dynamic response, clearance, and actuator geometry before the travel
angle is fixed.

## Extension

The mast telescopes: it contracts for transport and driving, and extends for
upper-storey work.

| Quantity | Target |
| --- | --- |
| Maximum extension and reach | about `6.5 m` |
| Contracted length for driving and transport | about `1.5` to `2 m` |
| Material | carbon-fibre telescopic mast |
| Removal | detachable for transport, maintenance, and recovery |

The `6.5 m` is the whole mast: about `1.5 m` contracted plus `5 m` of stroke. At
`75°` it puts the brush about `6.5 m` above the ground, which is what reaches
the `5.5 m` head of a period two-storey. Full stroke is available only from
about `46°`; below that, forward stability limits the stroke, down to about
`4.2 m` at the bottom of the working elevation band.

The candidate approaches are an off-the-shelf carbon water-fed mast with a
motorised extension retrofit, pneumatic extension, an antenna-style telescopic
mast with internal cables, and a hybrid of manual coarse extension with powered
fine adjustment. [The mast decision](#the-mast-decision) compares four complete
cases built from them. Pneumatic and internal-cable extension both add
substantial mass, and that mass belongs to the mast budget rather than hidden
inside the chassis target.

The mass cases that stability and handling must cover:

| Case | Mass | Meaning |
| --- | --- | --- |
| Unpowered carbon reference | about `1.5 kg` | lightweight reference for a mast of roughly the required reach, without powered extension hardware |
| Mechanical internal-cable mast | about `4.5 kg` | design case; the specification is `4.5 kg` or less |

The difference between `1.5 kg` and `4.5 kg` is not explained by one
component. It comes from sheaves, cable, bearings, shafts, a winch or capstan,
a motor and gearbox, section locks, collars and guides, fasteners, hose and
camera routing, and the structural reinforcement the extension mechanism
demands. Weight
reduction therefore starts with the whole system: keep the motor, gearbox, and
winch at the base wherever the mechanism allows, compare rated aluminium or
polymer sheaves against steel where groove pressure, bearing fit, water
exposure, wear, creep, impact, and fatigue allow, compare synthetic line against
steel cable with its abrasion, elongation, bend radius, termination, pretension,
and inspection questions, remove moving sheaves without violating cable bend
radius and fatigue, and separate fixed from moving-stage mass in every supplier
quote.

Extension length feedback, anti-rotation behaviour, hose routing that cannot
kink or snag, cable routing for the cleaning-head camera, a mechanical lock or
brake against collapse under load, and a transport lock or quick detach are all
required.

Extension speed is part of the stability envelope. Acceleration, deceleration,
and jerk create dynamic overturning load while the centre of mass is moving, so
the permitted speed falls as the margin falls, and every extension actuator
command must stay stable through its own worst-case stopping trajectory.

## The mast decision

The cable system is the leading candidate for powered extension because one
base-mounted actuator can coordinate several telescopic stages. It is not
selected.

The choice is between four complete architectures, and it is made on the whole
machine rather than on mast mass:

1. a lightweight unpowered carbon mast with manual extension and locks;
2. an internal-cable mast redesigned around base-mounted drive hardware and
   lightweight moving parts;
3. a pneumatic telescopic mast including its pressure source, valves, seals,
   locks, and control;
4. a hybrid with manual coarse extension and powered fine positioning.

The comparison covers complete system mass, moving-stage mass, the
centre-of-mass curve over extension, stiffness and deflection, backlash,
extension speed, controllability, behaviour on power loss, collapse prevention,
water ingress, fatigue life, field repair, supplier risk, and cost. Mast mass
alone is not a valid comparison when a competing architecture moves a
compressor, winch, motor, or locking hardware into the chassis.

The prototype path follows the measurement order rather than the ambition:

1. Validate reach and cleaning mechanics with a simple telescopic mast.
2. Use the `1.5 kg` unpowered carbon reference to establish the minimum
   practical stiffness, deflection, and manual cleaning behaviour.
3. Obtain or reconstruct a section-by-section mass breakdown for the `4.5 kg`
   design mast.
4. Bench-test the cable and pneumatic risks before selecting powered extension.
5. Add powered extension once stroke, stiffness, hose and camera routing, moving
   mass, and safe locking behaviour are understood.
6. Leave complex nested powered extension until head force and stability are
   proven.

The simulated mast is a separate description and does not decide this question.
`simulation/hardware-definition/` owns the section dimensions, the load
envelope, and the passive bending description it uses for P0, and
[hardware-definition ADR 03](../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)
captures that choice. Those parameters bound a reproducible simulation; they
are not a laminate, supplier, safe-working-load, buckling, fatigue, or
production decision, and measured sections, collars, hardware, hose, and damping
replace them when they exist.

## Cleaning head

The head follows proven water-fed practice: a brush, rinse jets, hose-fed
purified water, passive compliance between mast and brush, and an optional
contact sensor or force estimate. The baseline is brush and rinse only. It has
no squeegee and no pad unless testing shows the water-fed brush cannot meet the
cleaning-quality target.

Compliance is not optional. The robot will not know the front elevation
perfectly, so a compliant mount reduces the risk of striking glass or frame and
keeps contact through small base and mast error. A rigid mount is the wrong
default.

The brush has to stay on the glass across the working elevation band, which is
`73°` of pitch: at `30°` above the ground the head is `60°` off the glass, and
at `80°` it is `10°`. A flat face would be parallel at one angle only. The tips
therefore lie on a quarter-cylinder bed of radius `0.127 m`, with tufts on the
curved face, so the tangent point moves around the arc as the mast pitches; the
two end faces also carry tufts, which cover the pane edge
([hardware ADR 12](ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)).
The brush stays on the glass without a swivel. Passive compliance absorbs a few
degrees of positioning error and is still required; it is not what provides the
`73°`.

Head mass is assembled from parts, not assumed as one number:

| Part | Provisional value |
| --- | --- |
| Brush | `350 g` expected, `500 g` conservative first-pass design |
| Compliance hardware, fittings, sensors, local hose and cable | separate |
| Retained water | separate |

The `350` to `500 g` range applies to the brush alone. Stability calculations
sum every item into the measured complete moving head. The cleaning-head camera
is not head mass: it is fixed to the mast on two rods behind the head, at the
head's bottom edge and set back from its forward edge
([hardware ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)),
and its module, watertight enclosure, lens protection, mount, connector, cable,
and strain relief enter the mast-tip mass instead.

Brush force is unknown. The prototype measures actual force during manual
water-fed cleaning and during controlled robot passes before actuator sizing and
safety limits are fixed. Candidate sensing is a contact switch, a load cell, a
spring-deflection sensor, motor-current inference from mast and elevation load,
and a camera on the mast watching the brush contact. No single one of them
observes the head's true pose.

Bristle deflection is not a channel of its own. A sensor at the head reports
mast bending, joint play, head compliance, and bristle deflection as one sum,
and nothing in that sum identifies the bristles, so compression is never
measured directly. Contact is bounded on geometry the machine can produce — the
carrier's clearance to the pane surface — and the deflection only localises the
contact; pane coverage is credited from the carrier's pose and the gap it held
([cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression),
[03](../policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)).

## Brush pose

Actuator feedback reconstructs a nominal head pose from yaw, elevation, and
extension. It cannot observe elastic mast bending, joint play, head compliance,
mechanical slip, or impact displacement. An inertial unit measures acceleration
and angular rate; without an independent aiding source, integrating it does not
give a bounded absolute position. It remains useful for impact, vibration,
angular-rate, and short-dropout detection.

The leading low-cost experiment observes the head directly: one monochrome
camera, preferably one already on the machine, watching three or four
non-collinear near-infrared emitters on the rear or top of the head, with a
common wavelength range around `850 nm`, a matching band-pass filter if outdoor
tests demand it, and continuous, strobed, or coded emitters selected by test.
Pose comes from calibrated centroid and projective geometry, fused with absolute
yaw, elevation, and extension feedback, direct contact or force sensing, and
optionally a head inertial unit.

Three emitters are the minimum non-collinear set. Two leave orientation and
depth ambiguous; a fourth improves identification, partial-occlusion tolerance,
and failed-emitter diagnosis. Stereo and a global-shutter sensor are held as
upgrades, not paid for in advance: stereo adds depth observability and removes
monocular ambiguity at the cost of a second camera, optics, baseline
calibration, and synchronisation, and a global shutter is justified only if a
rolling shutter with short exposure or compatible modulation cannot stay inside
the error and diagnostic bounds. Structural sensing, including fibre strain
measurement, stays a complementary candidate with its own temperature
compensation, shape estimation, telescoping-section routing, and cost.

The cost hypothesis is about `$5` to `$10` for optical electronics at production
volume, reusing existing compute, power, camera integration, and head wiring. It
excludes enclosure, cable, connector, calibration, assembly, incoming
inspection, end-of-line test, maintenance, and conformity work, and no supplier
quote supports it.

Whatever is chosen, the channel reports head position, and orientation where
observable, in a documented robot frame with a timestamp, age, source set,
calibration revision, and a conservative error bound. Its channel state is at
least valid, degraded, or unknown: the controller always knows whether the
estimate is usable, and a stale value never stays authoritative. Missing, stale,
non-finite, geometrically impossible, under-constrained, or over-bound
measurements cannot authorize continued hazardous motion. Optical pose is
compared with kinematics and with whatever inertial, contact, compliance, and
load measurements exist, and a disagreement outside the validated envelope
raises a named fault instead of being averaged away. Losing the channel turns
water off and stops or holds mast motion; automatic retraction needs its own
validated trajectory and enough surviving measurement. The channel is never the
only protection against excessive glass or frame force, over-extension,
instability, collision, or uncontrolled motion, and emitter identity must
survive partial visibility so a swap or a failed emitter is detected rather than
believed.

The limits that decide it come from a hazard analysis before any data is
collected: required position and orientation error, update rate, latency,
measurement age, stopping distance, and fault-detection time. Those numbers are
preregistered, and they are not relaxed after failures are seen.
