# Hardware definition decisions

Numbered decisions owned by the hardware-definition feature. The entry format is
in [the docs conventions](../../docs-conventions.md#decisions).

### 01. The robot is described in URDF

**Decided:** `p0_robot.urdf` is the single hand-maintained robot description.
Xacro may generate it once the repetition justifies it; there is no second MJCF
copy. [The requirements](requirements.md#requirements) and [the
architecture](architecture.md) own the description rules that follow from this
choice: primitive collision, explicit inertia, backend-local indices resolved
from stable names, and the open-chain elevation actuator.

**Why:** URDF keeps link and joint names readable by common robotics tooling,
and those names are the mapping to later hardware.

**Rejected:** MJCF as the source, which carries richer actuator and contact
settings but narrows tooling and invites a second description.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the Genesis loader clauses move to MuJoCo, which loads the same URDF through
`MjSpec`.

2026-07-11

### 02. The P0 drive is skid-steer

**Decided:** the four wheels are driven as a left pair and a right pair. Equal
pair targets drive straight; differential pair targets curve. There is no
steering actuator. The four-wheel chassis, the required motion repertoire, and
the mechanism that must provide the measurement are owned by the PRD's [P0 robot
policy qualification](../../prd.md#p0-robot-policy-qualification) and by [the
requirements](requirements.md#requirements).

**Why:** the hardware reference defines no steering linkage, and skid-steer uses
only the wheels the chassis already has.

**Rejected:** Ackermann steering, whose geometry the hardware reference does not
define; an added steered axle.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the Genesis mechanics move to MuJoCo; the drive stands.

Superseded in part 2026-11-01 by
[06](#06-the-simulated-drive-is-differential-with-a-swivelling-front-pair): the
simulated drive is differential with a swivelling front pair; the product drive
stands.

2026-07-14

### 03. The mast bends as a passive reduced rigid beam

**Decided:** the mast bends through passive compliant joints, never through an
assigned deflection. Nominal 0.25 m collision-bearing segments carry two
orthogonal hinges each (6 contracted, 16 at intermediate reach, 26 at full
reach), with stiffness `EI/h` and damping `2ζ√(k·J)`. Here `E` and `I` are the
tube's bending modulus and second moment, `h` is the segment length, `k` is the
hinge stiffness, `J` is the inertia of everything below the hinge, and ζ = 0.70.
The segment length stays nominal at every reach, because squeezing 26 segments
into the contracted mast stiffens it until the step becomes unstable. A stepped
Euler-Bernoulli beam is the independent static reference: 0.1127 m of tip
deflection at 6.5 m reach under a 5 N load. The reference section and the load
envelope are in [the data models](data-models.md#elasticmastparameters).

**Why:** it measured 0.1256 m against that reference (within 12%), settled back
to within 0.00014 m of its resting position in five seconds, did not change when
the timestep moved between 0.001 and 0.004 s, and ran on CPU in tens of seconds.

**Rejected:** the analytic beam alone, which has no collision body or recovery;
a native finite-element body, which took over 90 s for 3 simulated seconds and
could not mesh a hollow stepped tube.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the hinges become MuJoCo passive joint stiffness and damping, with a physics
substep of at most 2 ms under the `0.01 s` control tick.

2026-07-16

### 04. Mast elevation is the independent coordinate

**Decided:** `mast_elevation` is a revolute joint about `+Y` between the
trunnion and the first mast section, and the two-ended linear actuator beside it
is a visual-only depiction with no collision shape and no calibrated
stroke-to-angle or force mapping. Every controller, policy observation, and
limit speaks in the elevation angle. The depiction must stay visually coherent
through the review poses.

**Why:** a URDF is a tree and cannot close the loop that the plate, trunnion,
boom, and two-ended actuator form. Giving the open depiction independent
collision boxes produced contact between two pieces of the same mechanism, which
is a false force rather than a represented linkage.

**Rejected:** an MJCF or a custom multibody source that can close the loop,
which buys a closed linkage at the cost of a second description; keeping the
depiction collidable and accepting the false body-to-boom contact.

**Amended (2026-11-01):** hardware ADR 15 chooses a nut-and-bolt elevation
actuator with a structural stop at each end of the working elevation band. The
coordinate stays independent and still carries the elevation; what remains open
is only the simulated representation, which is still a visual-only depiction
with a joint limit as its stop.

2026-07-15

### 05. Mast elevation is forward tilt from vertical

**Decided:** the `mast_elevation` coordinate is the forward tilt of the boom
from vertical, in radians: zero is the boom upright along `+Z`, and a positive
value leans it forward about `+Y`. Every runtime, policy, and simulator field
that carries elevation carries this value. An angle above the ground is
`90° − tilt`, derived once where a decision needs it and never stored.

**Why:** the description builds the boom along `+Z` at joint zero and the head
placement already converts the same value with `sin` forward and `cos` up.
Reading the field as an angle above the ground is what capped the stability
gate's reach at two to three metres on a nearly upright mast. Recording the
coordinate's zero and direction is what keeps the two conventions from being
confused again.

**Rejected:** carrying the angle above the ground in the contract, which moves
the conversion into the adapter, the head placement, the manual control
constants, and the rendering poses, for the same meaning.

2026-10-30

## Open questions

- [04](#04-mast-elevation-is-the-independent-coordinate) was written from the
  mechanism description as it stands. Hardware ADR 15 now chooses the
  nut-and-bolt actuator and its structural stops; elevation remains the
  independent coordinate, and only the simulated actuator representation is
  still open.
- [01](#01-the-robot-is-described-in-urdf) and
  [02](#02-the-p0-drive-is-skid-steer) are marked superseded in part by the
  MuJoCo decision. Which parts survive, and does the entry text have to say
  which?
- [03](#03-the-mast-bends-as-a-passive-reduced-rigid-beam) carries the beam rule
  and the parameter set together. Is where the parameters came from a separate
  decision?

### 06. The simulated drive is differential with a swivelling front pair

**Decided:** in the simulated robot the four wheels stay where they are and keep
their tyres, hubs, collision cylinders, and contact sensors. The rear pair stays
driven, as a left and a right wheel. The front pair swivels on a vertical
revolute at its mount and is not driven. The product drive is not decided by
this entry and stays outside it.

**Why:** the mobility requirement is `90°` in `5.0 s`, which is `1.5 rad` of
heading change in `5.0 s`. A four-wheel skid steer cannot reach it through the
contact solver: MuJoCo gives one friction coefficient for both tangent
directions, so a pivoting wheel spends its friction resisting the pivot.
Measured, a `0.30 rad/s` target turns the chassis at `2.2°/s`. An explicit
anisotropic tyre force was built far enough to drive a straight line, `0.44 m`
of travel with `4 mm` of drift, but its curve and in-place pivot break into a
`-2.7 rad/s` transient, so it is not a repair that can be relied on now. The
simulator's purpose here is to qualify a policy on a frozen policy qualification
suite, and the drive it exposes is the capability envelope the policy is
qualified against; a simulated rate has never been a claim about a physical
machine.

**Negative Or Cost:** two driven wheels instead of four, so less traction on
slopes, steps, and grass, which is what the P1 narrow passage and the P2 terrain
would test. Motion learned in the simulator transfers to a four-wheel skid steer
only up to the difference in the drive, and a policy qualified here is not a
policy qualification result for one.

**Rejected:** the tyre force for now, on that measured instability and the
`0.5 ms` substep it needs; lowering the mobility requirement; and free-base,
hidden-body, or velocity-write motion, which
[02](#02-the-p0-drive-is-skid-steer) already rejects.

**Validation And Revisit:** validated when the wheel-driven travel case passes
with the four contact sensors reporting and at least three wheels on the ground.
At seed `41` on the flat plane the built mechanism travels `0.402 m` at
`0.20 m/s` for `2.0 s`, and `±0.30 rad/s` reaches `1.479 rad` in `5.0 s`; the
accepted curve bound is `1.4 rad` because the passive caster's residual lateral
force sets the envelope. Revisit if two driven wheels cannot hold the P1 narrow
passage and the P2 terrain envelopes, or if the product drive is decided and has
to be represented.

2026-11-01

### 07. The simulated mast spends the tip section first

**Decided:** the four prismatic extension joints are driven in sequence, and the
topmost, thinnest, lightest one moves first. At semantic extension `e` the `i`th
joint counted from the top is out by `e` minus the strokes above it, clamped to
its own `1.25 m`, so the coordinate still reaches `0..5 m` and the measured
value is the sum of the four joints. The sequence is measured, not only
commanded: a section below advances only while every section above it has
arrived at its own setpoint, and holds its last commanded travel otherwise. A
tip stopped by a blocker therefore spends none of the lower strokes. Retraction
is never held: when the commanded total is below the measured total the split
is applied directly, so a section blocked short cannot hold the sections under
it and the telescope can always come back off a blocker. The
versioned assembly mass is `4.5 kg`, and the stepped-beam reference reflects the
same sequential overlap.

**Why:** the simulated mechanism has to be the one being qualified. Hardware
[ADR 11](../../hardware/ADR.md#11-the-mast-extends-sequentially) records the
sequential mast and rejects extracting every section together, but the backend
was still writing `extension / 4` to all four joints, which is exactly the
rejected alternative and the worst case for forward stability. It is also what
the stability calculation reads: the whole-machine centre of mass sat `63 mm`
higher and `23 mm` further forward at a `2.4 m` extension, and a sequential mast
is up to `52 %` more compliant at mid stroke than an equal-travel stepped-beam
reference, so the same reference can no longer be used with a joint-level
distribution it does not describe. An open-loop split also spent the lower
strokes while the tip was held short by a soffit or gutter, which is neither the
sequence above nor the machine being qualified.

**Rejected:** keeping the equal split behind a flag, which leaves two machines
and two reference models in the tree; giving each joint a rate of its own, which
turns one degree of freedom into four at every handover.

2026-11-01

### 08. The simulated brush is a convex tuft bed

**Decided:** the simulated brush is a tuft array whose tips lie on the convex
bed
[hardware ADR 12](../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)
describes: roots on a `0.0508 m` carrier, tips at `0.127 m`, bristles `0.0762 m`
radial, and every tuft slides along its own radial axis. A tuft's measured
compression is its slide displacement; the measured contact point is the
centroid of the *engaged* tips for localisation, while pane coverage is credited
from the carrier's pose and the gap it held
([cleaning ADR 03](../../policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre));
and a run reports the engaged width beside the compression. The tip envelope —
the `0.127 m` arc over `90` degrees plus the tufts on the two end faces — is
the collision envelope, and the engaged width on the curved face is the contact
envelope, `0.101 m` at the `0.010 m` working compression. The two are different
numbers and are not interchangeable.

**Why:** the URDF joint is `cleaning_head_fixed`, so a flat array shares the
boom's elevation. Measured on seed 801, the flat array touched on all three rows
at elevation `0.62 rad`, and on the leading row only at `0.80` and `1.047 rad`,
because the plate sat `34` to `60` degrees off the pane; its tufts also slid
along the plate normal, which was that same angle off the pane normal, so the
compression it reported was partly shear. A radial bed makes the compression the
quantity
[`ROB-006`](requirements.md#brush-contact) bounds, and it makes the contact
point measurable from the engaged set.

**Rejected:** keeping the flat array and scaling its height with elevation,
which leaves the slide axis wrong and is not the mechanism; measuring the mean
of every tip, which sits `2R/π` behind the tangent point and would aim the head
through the pane.

2026-11-01

### 09. The simulated outrigger locks when deployed

**Decided:** the stabilizer prismatic joint is a deployment axis. At or above
the `0.24 m` deployment interlock, a lock constraint holds the leg at its
applied pose and carries the support load; the position actuator's force ceiling
no longer limits the support. The lock releases when a retraction target is
accepted, and the deployment actuator still walks at `0.12 m/s` and presses to
the `0.285 m` support pose. The foot contact remains the measured support load.

**Why:** with the leg held only by the position servo, the measured support load
at the working elevation pushed it to `0.2127 m` against a `120 N` ceiling
(documented `300 N`), below the `0.24 m` interlock. A simulator that lets the
servo carry the load models a different machine from the one
[hardware ADR 14](../../hardware/ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load)
specifies, and every cleaning run stops at the same place.

**Rejected:** raising the actuator force, which hides the missing lock and fails
again above the new ceiling; softening the interlock or the support target,
which moves the failure rather than the load path; modelling the lock as
prismatic friction, which is not positive and depends on the load direction.

**Consequence:** the deployed leg holds a load above its actuator ceiling
without moving, and the runtime still sees the `0.24 m` deployment and the
measured foot load. The leg's force ceiling is a deployment value.

2026-11-01

Amended 2026-11-02: the lock is one joint equality per leg, holding the
prismatic axis at the extension captured when the deployment settles and
released before a retraction (`MuJoCoBackend.set_outrigger_lock`). The cleaning
path now reads the measured pad loads directly; the `60 N` declared floor is
gone.

### 10. The brush owns its contact stiffness

**Decided:** the brush is the only part that declares a contact pair. The
scene's material table carries friction and density, not solver softness
([the backend](../backend-mujoco.md#scene-contact-is-not-configured)).
Each tuft's collision sphere is posed so its outer face, not its centre, lies on
the `0.127 m` tip envelope. The tuft geoms carry `geom_priority = 1` with a
one-substep reference time, `solref = (0.002, 1.0)` and
`solimp = (0.99, 0.999, 1e-4, 0.5, 2)`, so the tip is a hard contact against the
pane. The compliance stays where the mechanism already has it: each tuft's slide
travel of `0.030 m` is what `ROB-006` bounds as compression, and its stop uses
the same near-rigid pair (`jnt_solref`, `jnt_solimp`). The pair is hard only for
the declared `5 g` tuft: a tuft that takes the `0.9 g` of its contact sphere
instead rings at `50 Hz` against the one-substep reference time and bounces up
to `5 mm` into the glass with the head held still. The visible brush is the
solid plastic carrier hardware ADR 12 describes — one `90` degree sector of
radius `0.0508 m`, built from `BrushParameters` at MuJoCo build time and wound
so its outward faces render — plus a visible bristle lattice on each
spring-mounted tuft body, one mesh from the carrier to the `0.127 m` tip
envelope. The lattice retracts with its tuft's measured slide, so the
compression a reviewer sees is the compression the run reports. The forty tuft
spheres are collision shapes in render group `3`. The description carries
neither a box nor a plate at the head: the rigid carrier the backend builds is
the one mesh that both draws and collides, and a flat stand-in would be a second
description of that part that reaches past the carrier into the bristles. The
recording reports the deepest tuft compression, and the run keeps the mean
beside it.

**Why:** measured on seed `801` `clean_window` against the centre-east pane. The
`brush=` field is the mean of forty tufts, so it read `0.0007 m` at a pose where
the edge tuft was `19.6 mm` into the glass. The visible brush was the URDF's
eight flat visual boxes at `x = 0.118` and `x = 0.148`: they are not collidable,
and at the `0.6 to 0.7 rad` working elevation they cover the leading `49 mm` of
a physical bed that fans `260 mm` behind them, so most of what a reviewer saw
was geometry the solver never touched. The tuft pair itself carried `5 kN/m`
against position servos that can apply `200` to `400 N`, so a press resolved
tens of millimetres as interpenetration instead of slide. With the tip pair
near-rigid, actuator commands that put the bed `0`, `5`, `20`, and `100 mm` past
the exterior pane face leave the tuft's outer face within `0.5 mm` of the pane
surface and the slide at or below its `0.030 m` stop; the boom can no longer put
the brush through the glass. The tuft is the only contact the mechanism has to
declare because MuJoCo has no bristle description: the slide already is the
compliance, so the tip only has to be hard.

**Rejected:** keeping the URDF flat visual and adding a curved collision volume
behind it, which is two descriptions of one part and leaves the visible one
non-colliding; giving every material its own contact softness, which is how the
sign error reached the scene and every box became a ghost; hiding the tufts
behind the flat visual, which hides the convex bed the mechanism actually has;
reporting the mean compression, which hides an edge-loaded bed.

**Consequence:** the brush is a visible quarter-cylinder carrier with one
visible bristle lattice per tuft, so the compression a reviewer sees is the
measured slide, and the recorded compression is the deepest tuft rather than a
bed average. A scene material can no longer change how the robot collides with
it. A brush mesh wound the other way is hidden by face culling and shows the
mast end behind it, which is what a reviewer saw before the winding was fixed.

2026-11-02

### 11. A camera is the lens its housing draws

**Decided:** every named camera frame is the lens its housing link draws. The
MuJoCo camera sits on the lens's outer face, looks along the lens axis, and
takes the housing's `+Z` as up. The lens stays a visual-only detail and the
housing is the contact shape the camera link draws, so a housing is never drawn
where the solver would not stop it. No camera is placed at its housing's centre
or on the body's own axes. The head camera's housing stays above the bristle arc
and behind the tips
([ADR 10](#10-the-brush-owns-its-contact-stiffness)).

**Why:** the four camera links arrived as a housing box with a lens barrel along
the link's `+X`, but the cameras were added at the body origin with an identity
rotation. The three drive cameras therefore looked along the body's `-Z`, down
at the ground, while their lenses pointed forward. `cleaning_head_camera` sat
`44 mm` behind its lens face, at the housing centre, and carried a quarter turn
about `+Y` alone: that aims it along `+X` but leaves the frame rolled `90`
degrees, so the pane's vertical edges lay across the image. A camera is the
thing the decoration draws, and a sensor anywhere else makes the drawn camera a
lie.

**Rejected:** hiding the housing in review frames, which takes the mismatch out
of the frame instead of fixing the pose; keeping the sensor at the housing
centre and moving only the lens, which leaves the camera behind its own lens;
rolling the frame at render time, which would leave the camera frame and the
frame it produces disagreeing.

**Consequence:** a frame rendered from a modelled camera never contains that
camera's own housing, and every camera frame is upright. On the head, the sensor
moves `44 mm` forward to the lens face, still `63 mm` behind the `0.127 m`
bristle tips, and a camera that shows a pane and a camera whose housing a
reviewer sees are now the same thing.

Superseded in part 2026-11-03 by
[hardware ADR 19](../../hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge):
the cleaning-head camera moves to the mast, so the head placement in the
Consequence no longer holds; the lens rule stands.

**Amended (2026-11-03):** every camera housing and the two rods that carry the
cleaning-head camera are contact shapes. A housing or support the machine
carries is not decoration, so it is never drawn where the solver would not stop
it. A visual-only lens is the one exception, because it stands proud of a
housing that already carries the contact.

**Why:** the rods were visual-only and passed through a wall that should have
stopped them, so a review could not tell a part that clears a scene member from
one that crosses it. Making the support collide is the smallest change that
restores the rule. Whether the mount then limits the reach is
[hardware ADR 19](../../hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)'s
open question, not a reason to keep drawing the support through the wall.

2026-11-02

### 12. The kinematics turn the pivot with the turret

**Decided:** the measured mast kinematics rotate the elevation pivot about the
yaw axis before they place the boom. The pivot is not a fixed point in the world
frame: the trunnion stands `0.139 m` from the yaw axis, so a yaw of `theta`
carries it around a circle of that radius instead of leaving it where the
measurement found it.

**Why:** measured on the P0 backend over elevation `0.35` to `1.10` rad,
extension `0` to `2.0 m`, and yaw `-0.5` to `0.5` rad, a pivot held fixed misses
the measured tip by `3.4 mm` at zero yaw, `21.7 mm` at `0.18 rad`, `26.4 mm` at
`0.22 rad`, and `59.4 mm` at `0.5 rad`. Turning the pivot about the yaw axis
first leaves `4.9 mm`, `5.6 mm`, and `10.6 mm` at those yaws, the last at the
full `2.0 m` extension where the boom's own weight bends it
([the mast-kinematics derivation](../../../scripts/numeric-derivation/hardware/mechanism/derive.py)).
The error is not academic: the cleaning stiles sit at yaw `0.18` to `0.22` rad,
where a fixed pivot is wrong by `21.7` to `26.4 mm` against a credit margin of
`20 mm`.

**Rejected:** correcting the error as an offset carried between waypoints, which
is what the executor does and which cannot follow a displacement that depends on
yaw; measuring a separate pivot per yaw, which is the same rotation with a table
in front of it.

**Consequence:** the brush point, and therefore the solve that aims at it, the
press, the wall clearance, and the credit all move together, and what is left
between the kinematics and the measurement is the boom's compliance. The turret
axis
and its anchor are part of the measured description, so a mechanism with a
concentric turret still works, and a shifted working position translates the
anchor with the pivot.

2026-11-03
