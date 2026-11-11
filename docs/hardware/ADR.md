# Hardware decisions

Numbered decisions owned by the hardware area. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 01. The chassis is wheeled rather than tracked

**Decided:** the machine drives on four wheels with rubber pneumatic or
semi-pneumatic tyres, slowly, as a positioning platform rather than a transit
vehicle. Rough grass and rock are low-speed supported ground only after testing.

**Why:** wheels cost less, are simpler to source and maintain, are more
efficient on paving and tarmac, are easier to clean after a wet job, and fit a
company vehicle.

**Rejected:** a tracked chassis, which is more capable on mud, deep gravel, wet
grass, and uneven garden ground but costs more, is harder to source, maintain,
and clean, and is worse on the hard ground most jobs are worked from.

2026-06-29

### 02. Two front outriggers support mast operation

**Decided:** the baseline support for mast operation is two front outriggers
deployed symmetrically forward and outward at roughly `30` to `45` degrees from
the forward axis, with the rear wheels held by a validated drive hold. Wider or
four-leg support is added only when a measurement shows the two-leg envelope is
insufficient.

**Why:** they carry the forward support that resists the mast's overturning
moment at less cost, complexity, and deployment space than four legs, and most
cleaning happens in front of the base.

**Rejected:** four outriggers as the baseline, which adds cost, mechanism, and
deployment clearance before any measurement justifies it.

2026-06-29

### 03. The lead screw sets mast elevation, not extension

**Decided:** the elevation axis is a linear actuator or lead-screw guidance
linkage near the rotating base that changes mast pitch. Reach comes from a
separate telescopic mechanism.

**Why:** the two axes answer different questions and need different mechanisms;
a pitch linkage is short-stroke and load-bearing, while extension needs several
metres of travel.

**Rejected:** using the lead screw as the extension drive, which the earlier CAD
draft implies and which cannot supply the stroke, stiffness, or collapse
protection that `6.5 m` of reach needs.

2026-06-29

### 04. Extension is chosen on the whole machine, not on mast mass

**Decided:** the extension architecture is selected by comparing the four
complete architecture cases in [mechanism](mechanism.md#the-mast-decision) on
complete-system mass, moving-stage mass, the centre-of-mass curve over
extension, stiffness, backlash, speed, controllability, behaviour on power loss,
collapse prevention, water ingress, fatigue, field repair, supplier risk, and
cost.

**Why:** a competing architecture can move a compressor, winch, motor, or
locking hardware into the chassis, so a quoted mast mass does not describe what
the machine carries or where it carries it.

**Rejected:** choosing on quoted mast mass, which would favour the unpowered
mast for a reason that does not survive the complete machine.

2026-06-29

### 05. The baseline cleaning head is brush and rinse only

**Decided:** the head carries a brush, rinse jets, and passive compliance, and
cleans with purified water. It has no squeegee and no pad.

**Why:** it reproduces proven water-fed practice and keeps one tool in contact
with the glass, which is the motion the mast is built to hold.

**Rejected:** adding a squeegee or pad to the baseline pass, which adds a second
tool, a change-over, and a second contact problem without a measured quality
advantage.

2026-06-29

### 06. Mast-tip thrust is not part of the baseline machine

**Decided:** no product configuration depends on a thrust unit at the mast tip.
The commercial envelope stays stable with thrust disabled. A thrust-assisted
envelope is investigated only if the support polygon keeps a positive failure
margin long enough for a validated stop and retraction after sudden thrust loss.

**Why:** the tip mass, projected area, vibration, power, response, and failure
behaviour may erase the benefit, and active thrust must never be the only thing
preventing an unrecoverable tip.

**Rejected:** treating thrust assist as a stability source, which cannot be
justified until the complete installed machine is measured against passive
alternatives.

2026-06-29

### 07. The working elevation band is 30 to 80 degrees above the ground

**Decided:** the mast works between `30` and `80` degrees above the ground, and
`75` is the mobility pose. Outside the working elevation band the machine
refuses the pose. Elevation is always quoted to a person as an angle above the
ground; the joint coordinate and its conversion are owned by
[hardware definition ADR 05](../simulation/hardware-definition/ADR.md#05-mast-elevation-is-forward-tilt-from-vertical).

**Why:** both ends follow from how a pane is worked, and the bottom is a
mechanism trade. A ground-floor pane is worked with the mast contracted, and a
contracted mast reaches the sill at `asin(0.51 / 1.5)`, about `20` degrees. The
last ten degrees need a longer elevation stroke and a stronger linkage, so the
linkage stops at `30`: the brush then reaches about `1.0 m`, and the `0.25 m`
strip above the sill is best-effort, which is glass the water running down
cleans anyway. The top is the closest permitted clearance with the full mast,
`acos(1.125 / 6.5)`, and ten degrees short of vertical is also where an
extension still has a wall-normal effect and the mast still has a gravity bias
against lateral wind.
[The reach study](research/computation/mast-reach-limits/README.md) derives both
ends.

**Rejected:** a working elevation band up to `90` degrees, where the brush sits
above the pivot and cannot reach a wall the chassis does not touch first; a
working elevation band ending at `20` degrees, which brushes the sill but adds
ten degrees of travel below the working range; a working elevation band ending
at `40` degrees, which leaves about `0.45 m` above the sill unbrushed, beyond
the best-effort strip.

2026-10-30

### 08. Full stroke is available only at the top of the working elevation band

**Decided:** the permitted stroke depends on the elevation. The full `5 m` is
available from about `46` degrees upward, and the stroke falls as the mast comes
down, to about `4.2 m` at the bottom of the working elevation band. The limit is
the front support edge's tipping margin
([13](#13-the-stability-gate-is-a-tipping-margin-per-support-edge)), not a fixed
maximum extension; `0.15 m` inside the line is its `0.10 g` form at full stroke.

**Why:** the mast's forward offset grows as `cos θ` while the support line does
not, so a pose that is stable at the top of the working elevation band tips the
machine at the bottom of it. At `30` degrees the full stroke puts the centre of
mass `94 mm` beyond the `0.15 m` line; at `46` degrees it sits on the line.

**Rejected:** one maximum extension for every angle, which the parameter set
this decision replaced expressed as a `20 N·m` minimum margin. At about `40 kg`
that margin is `5 cm` of centre-of-mass travel, and it allows full stroke from
about `40` degrees, where the centre of mass is `11 cm` inside the line against
the required `15`.

Amended 2026-11-01 by [11](#11-the-mast-extends-sequentially): the stroke
numbers above are recomputed for the `4.5 kg` sequential design mast. Under the
previous point-mass approximation the full stroke was available only from about
`60` degrees, falling to `2.5 m` at the bottom.

Amended 2026-11-02: the curve is evaluated on the packaging study's `21.8 kg`
chassis plus its `10 kg` tank, which is the P0 and P1 machine. The `10 kg`
chassis is a P2/P3 mass-reduction target; it does not govern the stability gate
or the stroke curve. The shipped `p0-feasibility-v1` still carries the `10 kg`
chassis, and `p0-mast-stroke-v1` still carries its conservative numbers; both
must be corrected to the packaging-study mass before they govern a run.

Amended 2026-11-02 (same day, later): the machine's mass is one component list
([18](#18-one-component-list-carries-the-machines-mass)) and the curve is
regenerated on it. Full stroke is available from about `55°` above the ground,
and the bottom of the working elevation band carries `3.92 m`, not `3.59 m`.

2026-10-30

### 09. The robot's mechanism proof comes from the P0 backend

**Decided:** the articulated robot, its wheel-driven travel, mast and outrigger
articulation, mast compliance, and compliant brush are proven on the P0 backend,
MuJoCo. Genesis is never a mechanism acceptance backend. Its scripts were a
frozen reference and were deleted with it, and the acceptance entry points will
be backend-neutral: `scripts/robot/evaluate_wheel_motion.py`,
`evaluate_articulation_motion.py`, `demonstrate_robot_brush.py`,
`evaluate_elastic_mast.py`, `demonstrate_runtime_elastic_mast.py`, and
`render_robot.py`. None of them exists yet.

**Why:** the description is complete, with 36 links, four continuous wheel
joints, mast yaw and elevation, four extensions, both outriggers, and four
camera frames, so what is missing is the binding that drives it instead of
writing the free base. Writing that binding in Genesis is new feature work on a
package that already cannot produce an accepted mechanism result, and there is
no mechanism result to re-prove, because the placeholder never produced one.

**Rejected:** doing the robot remediation on Genesis and labelling its output a
regression reference, which leaves the robot open until MuJoCo anyway and adds
feature work to a frozen package.

2026-10-31

### 10. The wind envelope is stated and reach trades against it

**Decided:** the machine works at full extension up to `6 m/s` mean wind and
`9 m/s` gust at the machine. Between `6` and `10 m/s` mean it works shorter:
permitted extension and mast speed fall as the measured or forecast wind rises.
Above `10 m/s` mean it refuses the job. The P0 unsafe wind case becomes `12 m/s`
mean with `18 m/s` gusts, replacing the `340 N` storm case, which is about
`40 m/s`.

**Why:** the only P0 wind case was a storm the product excludes and thirteen
times the machine's lateral limit, so no claimed weather could fail it and the
two-leg decision had never been bounded by a real case. Dublin's annual mean is
about `5.3 m/s` at `10 m`, with gusts near `12.9 m/s`, and suburban shelter cuts
that by `30` to `50 %`. The mast force is about `0.209·v²`, so `6 m/s` mean is
`7.5 N`, a `9 m/s` gust is `17 N`, and the recorded `20 N` nominal case is about
`9.8 m/s`.

**Rejected:** raising the limit to the machine's `11 m/s` lateral bound, which
leaves no margin for gust, slope, or tank fill level; keeping the `340 N` case,
which cannot fail.

2026-10-31

### 11. The mast extends sequentially

**Decided:** the telescopic extension is sequential, not linear: the topmost,
thinnest, lightest section extends to its stop before the next section moves,
and so on down. The stability calculation counts each section with a stroke and
a mass. At extension `e`, section `i` counted from the top is out by
`clamp(e` minus the strokes above it, `0`, its own stroke`)`, and its centre is
displaced by its own extraction plus every extraction below it, because the
sections above ride inside the sections below. The mast moment is the sum of the
section masses at those centres, not one point mass at half the extended length.
The design mass case is `4.5 kg`; the `1.5 kg` unpowered reference stays as the
architecture reference, and the earlier supplier-scope placeholder is retired.
The simulated mast binds the same order to its four prismatic joints and carries
the same `4.5 kg` assembly mass, so a recorded pose and a stability assessment
describe one mechanism
([the simulation decision](../simulation/hardware-definition/ADR.md#07-the-simulated-mast-spends-the-tip-section-first)).

**Why:** the single point-mass approximation put the whole mast mass at
`0.5 × (1.5 m + e)`, so a `2.8 m` stroke carried its centre to `2.2 m` while
the heavy lower sections were still nested. The sequential calculation puts it
at `1.6 m`, which is the machine being built, and it is what makes the `38°`,
`2.8 m` cleaning pose stable instead of marginal. The specification is
`4.5 kg` or less, so a gate on the supplier-scope placeholder described a
machine nobody is building.

**Rejected:** one point mass at half the extended length; extracting every
section together, which puts the heaviest section out first and is the worst
case for forward stability.

2026-11-01

### 12. The brush tips lie on a convex bed, not a flat face

**Decided:** the brush is a tuft bed on a quarter-cylinder carrier. The
cross-section is a `90` degree sector of radius `0.0508 m` (2 in); the tufts on
its curved face stand `0.0762 m` (3 in) radially, so their tips lie on a convex
envelope of radius `0.127 m` (5 in) concentric with the carrier. The tips
therefore meet a pane along the local normal `45` degrees each way of head
pitch, which is wider than the `73` degree swing of the working elevation band's
transverse axis, so the carrier does not articulate. The two flat end faces,
perpendicular to the carrier axis, carry their own tufts: they stand on the end
face at the carrier edge and lean `20` degrees outward from the front normal, so
every bristle points at the pane and the row covers the edge beyond the last
lateral tuft column. The long flat faces are the mount and carry no tufts. On
the curved face the contact patch is the engaged width `2√(2Rδ)`: `0.045 m` at
the `0.002 m` compression floor, `0.101 m` at the `0.010 m` working compression,
and `0.143 m` at the `0.020 m` ceiling. An end-face contact is a patch bounded
by the tuft length, not by the radius.

**Why:**
[07](#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground) fixes
the working elevation band, so the boom's transverse axis swings `73` degrees
across it and a flat face is parallel to a vertical pane at one elevation only.
Measured on seed 801, window `centre-east`: the head is rigid to the boom, so at
the pane middle (elevation `0.80 rad`) only the leading tuft row reached the
glass — three or four tufts of twenty-four — and at the pane bottom
(`1.047 rad`) the same; only the pane top (`0.62 rad`) touched across all three
rows. A flat face is a line contact for most of the working elevation band, its
bristles shear along the glass instead of compressing into it, and the `0.38` by
`0.12 m` footprint the plan credits is never the footprint that touches. A
convex bed needs no articulation: the tangent point moves around the arc, the
load stays normal to the pane, and the engaged width the plan may credit becomes
a computed number.

**Rejected:** a head pitch joint, which adds a degree of freedom and an actuator
to solve a problem the tool itself solves; a passive swivel, which is the same
articulation with unmeasured dynamics; keeping the flat face and sweeping a
finer raster, which still touches on the leading row and turns a `0.12 m` swath
into a `0.02 m` line.

**Consequence:** the measured contact point is the centroid of the *engaged*
tips, not the mean of every tip. On a half-wrapped bed the mean tip sits about
`2R/π ≈ 0.081 m` behind the tangent point, so a measure taken over the whole bed
aims behind the glass. The cleaning executor uses the engaged centroid to
localise contact; pane-coverage credit is taken from the carrier's pose and the
gap it held, not from that centroid
([cleaning ADR 03](../policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre),
[simulated brush](../simulation/hardware-definition/ADR.md#08-the-simulated-brush-is-a-convex-tuft-bed)).

**Photographs of the head:** five views in [`images/`](images/): the back of the
carrier with the tufts fanning past all four edges
([back](images/brush-head-back.jpg)), the side profile and its stand-off
([side](images/brush-head-side.jpg)), the fan at the end of the bed
([near end](images/brush-head-near-end.jpg)), the convex tip arc that meets the
pane ([tip arc](images/brush-head-tip-arc.jpg)), and the radial tips looking
down the bed's axis ([tip fan](images/brush-head-tip-fan.jpg)).

2026-11-01

### 13. The stability gate is a tipping margin per support edge

**Decided:** the stability gate reports, for each bounding support edge, the
horizontal acceleration the pose can absorb before the projected centre of mass
crosses that edge: `a = g·d/h`, where `d` is the perpendicular distance from the
projection to the edge and `h` is the centre-of-mass height. A pose is permitted
when each edge clears the disturbance that edge resists: the sides against the
declared wind envelope
([10](#10-the-wind-envelope-is-stated-and-reach-trades-against-it)), the rear
against the brush reaction, and the front against the mast's weight and its
motion inertia. The front requirement is `0.10 g`, which reproduces the shipped
stroke curve; the side requirement is about `0.22 g` at full extension from the
`9 m/s` gust. The single `0.15 m` clearance inside the front line is retired.

**Why:** a length in metres is not comparable with a force, and one length
cannot describe three directions. Measured on the shipped parameter set, the
`0.15 m` rule is equivalent to `0.43 g` at the `2.8 m`, `38°` cleaning pose and
`0.105 g` at the full-stroke pose — a `4×` change across the workspace for
one fixed number — while the declared wind is lateral and the rule measures the
front edge only. At full stroke the front edge gives `0.105 g`, the sides
`0.34 g`, and the wind needs about `0.22 g`, so the gate was ordering the
directions by a distance rather than by what each one has to resist.

| Pose | `d` front | `d` side | CoM height | `a` front | `a` side |
| --- | ---: | ---: | ---: | ---: | ---: |
| `2.8 m`, `38°` | `0.210 m` | `0.350 m` | `0.485 m` | `0.43 g` | `0.72 g` |
| `5.0 m`, `60°` | `0.107 m` | `0.350 m` | `1.022 m` | `0.105 g` | `0.34 g` |

**Rejected:** keeping the `0.15 m` line and adding a separate lateral check,
which leaves two incomparable criteria and no statement of what either resists.

**Consequence:** the stroke curve is re-derived from the front-edge requirement,
and each edge's requirement is quoted in `g`, so a wind change or a
brush-force change moves exactly one number. The front edge is the weakest of
the three at full stroke, which is expected: it resists only the mast's own
weight, while the sides resist the wind.

2026-11-01

### 14. A deployed outrigger locks and carries its own load

**Decided:** each front leg is a self-locking screw with a spring-applied brake.
The deployment motor turns the screw; once the leg is deployed, the screw and
the brake hold it, and the mast's support load passes through the lock into the
chassis. The motor is sized for the unloaded leg and the ground preload, not for
the support load. The lock engages at the `0.24 m` deployment interlock and
holds through the `0.285 m` support pose; it releases only for retraction, and
retraction is refused while the mast is not parked. The foot still measures the
support load the runtime and the stability evaluator read.

**Why:** measured on seed 801 at the qualified approach with the mast at its
working elevation, the front leg fell to `0.2127 m` under about `490 N` of
support load, below the `0.24 m` interlock, so every cleaning run stopped with
`MAST_PRECONDITION_FAILED`. The built position actuator's ceiling is `120 N` and
the articulation table's is `300 N`; neither holds `490 N`, and a larger motor
would hold it only by continuous current. A deployed leg is a strut, and the
load belongs in a lock rather than in a servo.

**Rejected:** a larger outrigger actuator, because the documented `300 N`
ceiling is still below the measured load and the force would be carried by
current, heat, and mass; a lower support target or a softer preload, which moves
the collapse point rather than the load path; an over-centre toggle, which locks
at one geometry and cannot hold the `0.24` to `0.30 m` range; relying on screw
friction without a brake, which is not a positive lock.

**Consequence:** the outrigger's force ceiling becomes a deployment ceiling, the
lock is the support path, and the simulator must represent the lock rather than
the position servo. The built `120 N` and the documented `300 N` are reconciled
as a deployment value.

2026-11-01

Amended 2026-11-02: the simulated leg carries the lock as a joint equality,
engaged when the deployment settles and released before retraction
([simulation ADR 09](../simulation/hardware-definition/ADR.md#09-the-simulated-outrigger-locks-when-deployed)).
The cleaning path feeds the runtime the measured pad loads, so the `60 N`
declared floor is gone.

### 15. The elevation stop is structural at each end of the working elevation band

**Decided:** the elevation is a nut-and-bolt (lead-screw) linear actuator
between two swivels, one on the chassis and one on the mast. At each end of the
working elevation band the stop is a rated structural part, a collar at the end
of the threaded length that transfers into the actuator housing, or a lug on the
mast bracket that reacts into the chassis, sized for the full external moment.
The screw length and swivel geometry put the nut's travel between those stops,
so the ends of the stroke and the ends of the working elevation band coincide,
`30` and `80` degrees above the ground. The machine therefore has no reachable
pose outside the working elevation band and no stowed-upright pose at `90`
degrees; the mobility pose is `75` degrees.

**Why:** the working elevation band is where a pane is worked
([07](#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)):
below `30` degrees the brush is under a ground-floor sill and the pose buys
nothing, and above `80` the brush sits above the pivot and cannot reach a wall
the chassis does not touch, while an extension loses its wall-normal effect and
the mast loses its gravity bias against lateral wind. Making the ends of the
working elevation band structural stops means a lost actuator command, a bad
calibration, a field technician, or a script cannot put the mast where it cannot
work. A joint limit or a software envelope can be passed: an overturning moment
moved a soft joint limit past its end. A stop that depends on the nut bottoming
on the thread or on a commodity actuator's internal bumper is sized for stall
torque, not for the mast's external moment, and it moves when a swivel pin
wears. A stop on the mast bracket and the chassis holds the angle in joint space
and carries the reaction straight into the chassis, not through the screw,
thrust bearing, gearbox, and motor mount. It also removes the invented stowed
pose at `0` rad that the simulation was seeded into.

The actuator is a nut-and-bolt because a trapezoidal screw whose lead angle is
below the friction angle is self-locking: it holds the mast where it is on power
loss without a brake, and wind cannot backdrive it. The working elevation band
is `50` degrees of rotation at a small radius, so the stroke is short, the screw
is stiff, and the actuator is a commodity part. Motor size is not the reason:
the P0 elevation joint allows `100 N·m`, a `10 m/s` wind on the full mast is
about `68 N·m`, and any reduction, screw or worm, brings either to a few `N·m`
at the motor. An actuator command past the stop stalls the motor, so current or
limit detection still protects the drive; the stop bounds the pose, not the
motor.

**Rejected:** a longer screw with software stops at the working elevation band
ends, which leaves mechanical travel that an actuator command or a fault can
enter; relying on the nut bottoming on the thread or on a commodity actuator's
internal bumper, which is sized for stall torque rather than the external
moment; a separate bumper or spring at each end, which is a second part to size,
load, and maintain; relying on a joint limit, which is soft under an overturning
moment; a counterbalance spring alone, which lowers drive torque but neither
bounds the pose nor holds it on power loss. The closest alternative is a
self-locking worm-gear rotary drive at the trunnion: a constant moment arm, no
exposed screw, an encoder in joint space, and a stop lug that reacts straight
into the chassis. It loses on cost and backlash, the two places the screw is
better, and it would win if stop rigidity outweighed them.

2026-11-01

### 16. The outrigger mount height keeps the deployed stance still

**Decided:** both leg mounts sit `50.4 mm` higher in the chassis frame than the
built geometry. The support pose stays at `0.285 m` and the front support edge
stays at `0.497 m`. Raising the mount moves the first pad contact from
`0.084 m` to `0.252 m` of extension, because the pad now has `50.4 mm` further
to drop before it meets the ground; the pad's compression at the support pose is
unchanged at `10.0 mm`. At that mount height the chassis does not move
when the legs deploy: the measured rise at the support pose is `2.1 mm` and the
pitch is `0.54°` against `17.2 mm` and `4.75°` as built, and the residue is the
unlocked servo yielding under the pad load, which the deployed lock
([14](#14-a-deployed-outrigger-locks-and-carries-its-own-load)) removes.

**Why:** the leg axis is pitched `17.5°` below horizontal, so reaching the
support pose drags the pad `60.4 mm` below the plane the wheels hold. On a free
machine that over-travel lifts the chassis and pitches it nose-up; on an
anchored chassis it becomes pad contact force instead, `548 N` across the two
pads in one measurement, because the weld removes the only way the over-travel
could go. Neither is a support function.
The stability gate reads the support polygon and the centre of mass, and the
reported support loads only gate sufficiency and freshness, so loading the front
pads harder than the rear wheels adds no margin: the stance is the same stance,
distributed more unevenly. The lift is the price of the leg pointing where it
points, not of the front edge.

**Rejected:** keeping the mount and accepting the pitch, which is a `4.75°`
frame error at every working pose and buys nothing; shortening the support pose
to remove the over-travel, which pulls the front support edge from `0.497 m` to
`0.363 m` and takes the stroke at the bottom of the working elevation band with
it; softening the pad spring so it absorbs the over-travel as travel, which lets
the stance sag as the mast's moment grows.

**Consequence:** the folded pad hangs `4.3 mm` below the chassis underside, so
the folded clearance stays a P2 item and is the pad's own height or a shell
recess, not the mount. Deploying the legs is an acceptance: the chassis height
and attitude the wheels hold are the same after deployment. Every number here
comes from
[the stance derivation](../../scripts/numeric-derivation/hardware/stability/derive.py).

Amended 2026-11-02: the leg behind these numbers is a **stub**. The mechanism
carries a `0.3 m` prismatic stroke at `17.5°` below horizontal with a cylinder
foot and a compliant pad, all chosen when the MuJoCo backend was built rather
than specified. The `50.4 mm` is therefore a correction to that stub's travel,
not a product requirement: a leg whose stroke puts the pad on the ground at the
support pose needs no raise, and every number in this decision moves with the
real leg. What survives a redesign is the acceptance — deploying the legs leaves
the chassis where the wheels put it — and the preload the gate needs. The leg
itself is an owner action in [the hardware todo](todo.md).

2026-11-02

### 17. The machine measures its own tilt

**Decided:** a six-axis inertial sensor — three-axis accelerometer and
three-axis gyroscope — is mounted rigidly to the chassis and reports the gravity
direction in the chassis frame, fused to a pitch and a roll, within a `0.1 s`
freshness bound. Three consumers read it: the mast kinematics calibration, which
needs the chassis rotation to turn a target in the world frame into joint
angles; the
stability gate, whose gravity vector is otherwise assumed vertical; and the
runtime safety seam, which has no tilt field today and so cannot refuse an
unsafe stance.

**Why:** the angle is an input, not a consequence. The planning path reads the
chassis rotation from the simulator's body matrix, so a pitched machine plans
correctly in simulation and a physical machine would have nothing to read. The
stability gate takes a slope and the cleaning path leaves it at zero, so the
gate computes a margin for a level chassis on level ground: on a `6.9°`
cross-slope, or after a deployment that leaves the chassis at an angle, the
number describes a stance the machine is not in. The accelerometer gives the
steady gravity direction and the gyroscope covers the transients — leg
deployment, mast acceleration, brush contact — where acceleration alone corrupts
the accelerometer. The accepted slope of `0.12 rad` already exists as a refusal,
so the measurement has a bound to land in.

**Rejected:** deriving the tilt from wheel and joint geometry, which turns a
`1 mm` wheel-radius error into a permanent angle error and cannot see the legs'
compression; using the mast's own attitude, which deflects under load by more
than the angle being measured; assuming level, which is what the gate does now
and is wrong on every slope and after every deployment.

**Consequence:** the safety seam carries the measured tilt with its freshness
bound, and a stale tilt is a refusal beside the support and wind freshness
checks; the stability gate's slope input becomes the measured gravity direction
in the chassis frame and is renamed to say so; the terrain slope stays as the
plan's prior, so the working position is chosen before deployment and the
measurement corrects the pose afterwards, and a measurement that disagrees with
the prior beyond a bound re-plans rather than silently correcting.

2026-11-02

Amended 2026-11-02: the simulated machine carries a three-axis accelerometer
and gyroscope rigid to the chassis, fused by a complementary filter into a roll
and a pitch with the sample's simulation time. The runtime safety seam carries
the measurement and refuses mast operation with `MISSING_TILT`, `STALE_TILT`, or
`UNSAFE_TILT`; the stability gate reads it as its gravity direction; and the
mast kinematics calibration takes its roll and pitch from the measurement, with
only the heading from the base pose. See
[hardware data models](../simulation/hardware-definition/data-models.md#enums)
and the stability requirements' 3 and 11.

### 18. One component list carries the machine's mass

**Decided:** the machine's dry mass is one list of components, each with a mass,
a centre in the chassis frame, and a shape. The build places one mass-only body
per component rigid to the chassis and sets the mass and inertia of the body
that carries the rest — the wheels, the front steering swivels, the outrigger
legs, feet, and pads, and the elevated camera. The chassis link itself carries
no mass and no inertia. The stability gate reads the same list, lifting it into
the ground frame by `chassis_height_m`, and the tank's water is one variable
mass at the tank shell's centre. The declared base mass must equal the sum of
the components, and the built mechanism must equal the list.

**Why:** the three numbers that described the machine disagreed. The simulator's
base was `14.93 kg` with its centre at `(+40, 0, +137) mm`; the packaging study
says `21.81 kg` at `(-51, -3, +89) mm`; and the gate carried a `10 kg` chassis
at `(0, 0, 0.2)` with its tank at `(0, 0, 0.12)`. A movement decided by the
policy, refused or allowed by the gate, and carried out in the simulator was
therefore decided on one machine and performed on another. The components are
not a gain in simulated dynamics — twenty-seven point masses are dynamically
equivalent to one body with the same mass, centre, and inertia tensor — they are
the only way all three descriptions become the same one. They also replace a
hand-written chassis inertia with a derived one, which is the number the mast
moment actually fights, and let a half tank move the centre without anyone
recomputing a lump.

The list is the packaging study's twenty-seven components plus the parts the
study does not describe, and the difference is itemized rather than absorbed:
two front-wheel steering swivels at `0.08 kg`, the elevated camera sleeve and
mast at `0.20 kg` each, and a stabilizer build of `1.2 kg` per side against the
study's `1.0 kg` assembly. The dry base is `22.773 kg`, `0.96 kg` above the
study. The gate counts the stabilizer components at their deployed position,
because the stance it evaluates is the one with the legs down.

**Rejected:** one lumped chassis with a hand-written inertia, which is where the
drift hid; having the application read the derivation's cached result, which the
derivation layer forbids because a cache is a value another derivation reads,
not a program input; versioning the component file and migrating it, which is
process around a file an engineer edits by hand while git is the history.

**Consequence:** `StabilityParameters` loses `chassis_mass_kg` and
`chassis_com_m` and gains the components and the chassis height;
`config/stability/p0-feasibility-v1.json` no longer restates the mass, the tank,
or the chassis centre; the URDF's `10 kg` chassis and the mass of the
elevation-actuator depiction, which the study already counts on the chassis, go
to zero; the stance derivation asserts the built mass against the list instead
of overwriting the chassis to match the study; and the stroke curve is
regenerated, so full stroke is available from about `55°` above the ground and
`3.92 m` at `30°` instead of `3.59 m`.

2026-11-02

### 19. The cleaning-head camera is set back from the mast's forward edge

**Decided:** the camera that provides the `cleaning_head` role is fixed to the
mast behind the cleaning head, with the nearest point of its housing at least
`0.25 m` behind the mast's forward edge. The lens sits at the cleaning head's
bottom edge, not on a raised stalk above the head. Two rods fixed to the top
mast
section carry the housing; the camera is mounted to neither the head nor the
brush. It looks forward from behind the head at the brush contact, and no part
of it stands in the brush's contact envelope. The mount is mast-relative, so a
brush swivel, a head change, or a brush replacement does not move the camera. A
fisheye lens covers the contact face from the setback, so field of view never
pulls the housing forward.

**Why:** the housing sat on the cleaning head above the brush. In the simulated
robot it stood over the brush's contact face and hid about half of it, so the
brush met the pane over the rest. A camera raised above the head is a second
obstruction and a stalk the mast has to carry. The bottom edge is the lower
position: it fits under a soffit or a deep reveal that a top-edge mount meets,
at the cost of the water film and debris the lens collects, which the shield
and wipe mitigate. A `0.10 m` setback still read as part of the brush in a
scene view, so the housing stands `0.25 m` behind the mast's forward edge on a
distinct rear boom. The position is the best of four bad ones, not a clean one:
[the constraints](architecture.md#cameras-and-sensing-hardware) name why a
lower, higher, front, or farther-back lens also fails. The head is the part
that is meant to change; a swivel on it would make "behind the brush" a
reference that moves. The mast carries the head and does not move with it, so a
setback from its forward edge is a pose the machine can keep.

**Rejected:** keeping the housing on the head and moving it only behind the
bristle tips, which
[hardware-definition ADR 11](../simulation/hardware-definition/ADR.md#11-a-camera-is-the-lens-its-housing-draws)
recorded and which still leaves it over the contact face; defining the setback
from the brush or from the head, which a swivel or a head change makes
ill-defined; raising the housing above the head on a stalk, which is a second
obstruction and adds height at the mast tip; sitting at the top edge, which a
soffit or a deep reveal meets before the brush reaches the top of the pane;
recovering the field of view by putting the housing on a forward bracket, which
returns it to the contact envelope.

**Consequence:** the cleaning head carries the brush, its backing, and the rinse
jets; the camera package moves to the mast, so the head-mass table in
[the mechanism](mechanism.md#cleaning-head) and the stability derivation move
the package to the mast tip. The rear boom enters the swept envelope. The two
rods are collidable details of the top mast section; the camera housing
remains the contact shape on the camera link. The bottom edge addresses the
overhang case; the dirty-lens case is not solved: the lens sits in the water
film and the debris the brush leaves, and the shield and wipe decide whether it
stays usable. The mast stands in the centre of the view, so the fisheye and the
side offset of the two rods are the available view. The alternatives are in
[the open question](#open-questions). The role keeps its name because it names
the view, not the mount. The simulated
camera link's parent, the housing's collision body, and the tests that place it
on the head move to the mast with the implementation. The policy's
tool-pose channel still reads the cleaning-head camera; that camera now observes
the head from the mast, which is the arrangement
[the brush-pose experiment](brush-pose.md) already proposes.

2026-11-03

### 20. The pose camera watches the mast from the base

**Decided:** the camera that provides the
[brush pose](brush-pose.md) is mounted on the base and
looks up the mast. It does not ride the bend it measures, so one image carries
the marker at each section exit and the constellation on the cleaning head, on
one timestamp and one calibration.

**Why:** a camera on the mast rides the bend it is meant to measure. It can
report the head relative to the mast tip and nothing about the mast below it,
which is where most of the deflection accumulates.

**Rejected:** the cleaning-head camera as the only source, which sees the head
and not the mast; a second camera at the tip, which adds tip mass and still
cannot see the lower stages.

2026-11-03

Amended 2026-11-03: the camera is the elevated camera, not a second module. It
is on the chassis side and looks up the mast, so the placement above stands, and
it measures while it is held at home
([27](#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).

### 21. A pose marker sits at each section exit

**Decided:** one near-infrared pose marker sits at the exit of each of the four
telescopic sections, just below the rim, and a constellation of three or four
markers sits on the cleaning head. The exit of a tube is one of the reduced
beam's four upper bending stations, so the measurement basis and the mechanism
description name the same stations
([simulation hardware-definition ADR 03](../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)).

**Why:** sequential extension means a section's marker emerges when that
section is driven, so occlusion by the section above is solved by the mechanism
rather than by an algorithm. The chain degenerates as the mast contracts, where
the deflection is smallest because it grows with the cube of reach.

**Rejected:** markers on the section walls, which slide under the next section
and disappear; a single marker at the tip, which measures a pose and cannot
resolve the shape that produced it; two markers per section as the baseline,
which doubles the cable through every overlap for a redundancy the stall and the
gross shape do not need. A second marker per section is the upgrade when a
station-by-station comparison against the reduced beam is wanted.

2026-11-03

### 22. A pose marker is identified by its modulation

**Decided:** each pose marker emits at its own frequency, and the camera
separates them by demodulating a short exposure. Identity never comes from a
marker's size or its colour.

**Why:** tube diameters differ by a few millimetres, which is sub-pixel at the
far end of the mast, and the sensor is monochrome so colour is not available. A
frequency is separable in one image, survives a partial occlusion, and reports a
failed marker instead of silently reassigning it.

**Rejected:** identity by ordered position along the chain, which a contracted
mast collapses and one misdetection reorders; identity by size, which is below
the sensor's resolution at range; continuous unmodulated emitters, which a
reflective pane and a sunlit wall outshine.

2026-11-03

### 23. The mast tip carries an inertial unit

**Decided:** a six-axis inertial sensor is rigid to the mast tip beside the
cleaning-head camera package. Its mass enters the mast-tip mass the stability
calculation carries, and its cable shares the camera harness.

**Why:** the wobble the preload is sized against happens faster than the pose
camera can close a loop on. A `50 ms` camera keeps `45` degrees of phase margin
only below `2.5 Hz`, and the head moves `35 mm` in one sample at the reference
deflection, so the optical channel cannot be the fast witness. The encoder is
upstream of the gearbox, the mast, and the head compliance, so it reports what
was asked for. The inertial unit is the only channel whose bandwidth covers the
oscillation, and the optical channel bounds its drift in return.

**Rejected:** relying on the pose camera alone, which leaves the ring unobserved
between frames; a second inertial unit on the camera mount
**to explain a compliant mount**, which senses a mounting defect instead of
fixing it (the camera unit
[29](#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)
adds is not that: it measures a camera that rides a mast and turns, not a
springy bracket); deriving the rate from the encoder, which is upstream of every
flexible element.

2026-11-03

### 24. The elevated camera turns to look around

**Decided:** the elevated camera is not a fixed forward view. It turns inside a
semisphere housing, and the machine can point it at what it needs to look at:
the front elevation, a window it is choosing, or a view the remote supervisor
asks for. The housing is the black semisphere of the CAD draft, and the camera
sits inside the shell.

**Why:** a fixed forward camera answers one question and the machine asks
several. The elevated view serves window detection, pane selection, the remote
view, and a person's second opinion on a job, and those are not the same
direction. The retraction already exists for transport and the narrow-passage
envelope, so a housing that turns adds a motion the mount already tolerates.

**Rejected:** a fixed forward module, which spends a deployable mount on one
direction; a 360 degree module, which covers every direction in one sealed unit
but spends its unit price and its off-axis calibration accuracy on a field of
view this mount does not need.

2026-11-03

### 25. The pose channel uses a camera that does not move

**Decided:** the pose camera of
[brush pose](brush-pose.md#the-camera) is a dedicated module on a fixed
mount. It does not pan, it does not tilt, and it does not share the elevated
camera's housing.

**Why:** the channel measures the transform between the lens and the base. A
camera that turns changes that transform with every pan, so the measurement
would depend on the encoders, the backlash, and the calibration of a second
mechanism, and the unmodelled compliance the channel exists to remove would come
back through the mount.
[ADR 20](#20-the-pose-camera-watches-the-mast-from-the-base) puts the camera on
the base to stop it riding the bend; a turning mount would put a bend of its own
back in the chain.

**Rejected:** reusing the elevated camera, which saves a module and costs the
fixed baseline the measurement is; a pan and tilt pose camera that tracks the
mast tip, which adds a control loop between the measurand and the sensor; an
unindexed rotating housing, whose pointing direction is unknown.

2026-11-03

Superseded 2026-11-03 by
[27](#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home):
there is no second camera. The elevated camera measures while it is held at
home, and the mount's repeatability is what replaces the fixed mount this entry
assumed.

### 26. The elevated camera's pointing follows the physical mode

**Decided:** the elevated camera's pan and tilt are actuators, so the physical
mode says when they may move. It points only in `MOBILITY`, inside the swept
envelope the narrow-passage rule validates. Every other mode holds it at a home
direction. The one permitted exception is a bounded deviation during
`MAST_OPERATION` that returns to home before the next mast movement, and that
return needs a reference on each axis.

**Why:** the two phases ask opposite things of it. Moving through a corridor the
machine needs to see where it is going, and the housing is one part of a fixed
envelope. Beside a wall with the mast up, every extra degree of freedom is swept
volume next to the property, and this is the one phase where the camera must not
add any.

**Rejected:** free pointing in every mode, which makes the swept envelope a
function of an action exactly where the machine stands closest to the property;
a fixed view in every mode, which spends a deployable mount on one direction and
loses the view the chassis needs; an unindexed housing, whose home direction is
wherever it happened to stop.

2026-11-03

Amended 2026-11-03: the physical mode does not gate the actuator. The camera
turns inside its shell, and the shell is what the swept envelope contains, so a
turn inside it adds no volume; what the mode gates is what the pointing costs
the measurement
([28](#28-any-caller-may-point-the-camera-and-the-pose-pays)).

### 27. The elevated camera provides the brush pose while it is held at home

**Decided:** there is no second camera. The elevated camera is the measuring
camera, and it measures only while it is held at a home direction during
`MAST_OPERATION`. It may deviate there for a bounded interval and returns to
home, and the [brush pose](brush-pose.md) channel is unknown until the return is
verified ([26](#26-the-elevated-cameras-pointing-follows-the-physical-mode)).

Held is not the same as trusted. The channel needs the camera's own direction to
be *measured*, not assumed from a home position that the mechanism is expected
to have returned to. Each axis therefore carries absolute position feedback on
the output side, so the reading is the lens's direction rather than the motor's.
That removes the repeatability requirement: a return that lands a degree off is
a measured degree, not an unknown one. The lock stays, for a different reason,
because a camera that moves during an exposure blurs the marker and dates it
wrongly.

The camera's own mast is not the worry. It is a fraction of the cleaning mast's
length, and tip deflection falls with the cube of length, so its tube does not
move enough to matter. The joint does, and that is what the paragraph above
asks for.

**Why:** one camera covers both jobs, and the two jobs want opposite phases. The
mast operation is the only phase where the pose matters, and it is the one phase
the camera is parked; while the chassis moves the mast is contracted and there
is no pose to measure, so the camera is free exactly when the measurement is
worthless. A second camera would also add a lens, a mount, a cable, a
calibration, and a stream to a computer specified as single-board class, and
the pose the policy consumes is a few numbers in the belief state, not a second
image.

**Rejected:** a second fixed module, which buys a mount and a calibration chain
for a measurement the carried camera can make; pointing during mast operation,
which makes the transform a function of the action and puts the unmodelled
compliance back in the chain; an unindexed housing, whose home is wherever it
stopped.

2026-11-03

Amended 2026-11-03: the rejection is of pointing as the camera's normal
condition during mast operation, where every angle would have to be calibrated
and the markers kept in view while it tracks the head. A bounded, deliberate
deviation is admitted by
[28](#28-any-caller-may-point-the-camera-and-the-pose-pays): the direction is
read from the axis feedback, the channel is unknown while the camera is away,
and the return is verified before the pose is trusted again.

### 28. Any caller may point the camera, and the pose pays

**Decided:** no physical mode gates the pan and tilt. While the chassis moves
the camera points anywhere inside the swept envelope the narrow-passage rule
already validates. While the mast operates it is held at a home direction, and a
deviation is permitted under two bounds:

- a pointing window of about `1 s`, after which the camera returns to home on
  its own, whether or not the caller is still asking;
- a threshold of half the horizontal field of view, about `30` degrees for the
  `60` degree lens this document assumes, below which the pan and tilt do not
  move at all.

The one-second window is the owner's figure of 2026-11-03. The threshold is a
share of the field and not a noise floor. A turn costs the same second of
channel at any angle, so the smallest turn worth making is one that brings
something new into view, and a turn below half a field mostly repeats what is
already in frame. The stricter variant is a whole field, about `60` degrees,
where no part of the new view may repeat the home view.

The [brush pose](brush-pose.md) channel is unknown from the moment the window
opens until the return is verified from the absolute feedback on each axis. The
current policy owns no pointing action; the mechanism and both bounds exist so
that giving it one later is a decision with a measured cost.

**Why:** the two bounds do different jobs, and either alone leaves a hole. The
window bounds how long the measurement is missing; the threshold decides whether
the spend was worth making, because a turn costs the same second whether it is
five degrees or fifty, and a turn that repeats the view buys nothing for it. The
threshold also retires the case that would otherwise spend the channel
continuously: a policy's jitter is far below half a field, so a continuous
output does not open windows. Without the window an abandoned or wrong request
could leave the camera away for the rest of the job, and the machine would
report a pose it was not measuring.

Together they make the cost about a second plus a return and a check, which the
executor can weigh against the pane it is on. The camera turns inside its shell
and the shell is what the swept envelope contains, so a bounded turn beside a
pane spends measurement time and no geometry.

**Rejected:** the mode gate of
[26](#26-the-elevated-cameras-pointing-follows-the-physical-mode), which forbids
a motion that adds no swept volume; free pointing during mast operation, whose
worst case is a machine that reports a valid pose it is not measuring; a window
that stays open while the caller keeps asking, which is free pointing with a
deadline that never arrives.

**Consequence:** a window does not cross a mast movement. A request that arrives
while the mast moves is refused with a reason rather than queued, and the return
completes before the next pose.

2026-11-03

### 29. The optical channel measures position, and the inertial units measure pose

**Decided:** the elevated camera's channel measures the head's **position** and
the mast's **shape**. It does not solve the head's orientation. The orientation
is supplied by three inertial units: one rigid to the chassis, one rigid to the
camera, and one rigid to the mast tip beside the brush. The camera inertial unit
and the head inertial unit give the relative camera-to-head rotation the optical
solve consumes; the chassis unit gives the vehicle's orientation. The camera
unit measures the housing's own direction, not a compliant mount's deflection;
[23](#23-the-mast-tip-carries-an-inertial-unit) rejects the second reading only.

The head markers are four coplanar emitters on the head's bottom face, spread
across the brush, where the base camera sees the plane nearly fronto-parallel.
Because the rotation is known, the estimator solves the translation alone, as a
linear least-squares over the marker bearings. Centroid noise is modelled at
`1.0 px` as the conservative case, with `0.1 px` as the stretch a
higher-resolution or deliberately defocused spot has to earn; the exact-centroid
chain is not the claim.

Both groups feed the one estimate. The four section bearings constrain the
shape, the rigid chain carries that shape to the head, and the four head
bearings observe the head directly. The two groups are averaged within the
exposure, so the mast markers also denoise the head position; the redundancy is
eight bearings against the translation and the elastic coordinates together.

The camera's own direction is measured on every exposure: the camera inertial
unit gives the gravity-referenced part and the pan and tilt feedback the rest.
The home view is the calibrated preferred direction, not an assumption.

**Why:** the camera is a bearing sensor, and its pose solve is weakest in the
two quantities it is worst at. A rear-face plane is edge-on to a camera that
looks up the mast, so the pose solve is degenerate under any noise; a
fronto-parallel plane leaves the plane normal's tilt nearly unobservable,
because a few degrees of tilt changes a head-sized target's projected size by a
fraction of a pixel. The gap lies in the image plane and is the well-conditioned
direction: `3.1` to `6.8 mm` per pixel at `3.0` and `6.5 m`, and the four-marker
translation solve gives `2.09` and `4.82 mm` at those ranges under the
conservative `1.0 px`. The rear-face group is not useless once the rotation is
known — its translation gap is `5.86` and `13.24 mm` — but it is three times
worse conditioned, its along-pane error is three times larger, and it sits
behind the brush where the camera sees it edge-on. The brush tolerates `±5°`
(`maximum_tilt_rad`), and the inertial units are far better than that at a
higher rate. Asking the camera for orientation asks it for its worst
measurement, while its unique contribution is the absolute position and the
shape.

**Rejected:** the rear-face planar constellation, which is degenerate under
noise; a 3D constellation with a general PnP, which recovers a rotation the
inertial units already have and leaves the translation worse conditioned;
dropping the camera, because neither the inertial units nor the encoders observe
the absolute tip position or the bending shape; an emitter at the camera,
because the mast markers already give the camera its reference and a lens cannot
image its own housing.

**Consequence:** the contract loses its orientation row. `±5°` is the brush's
tolerance and the inertial units supply the orientation; the translation solve
needs their relative rotation better than about `0.5°`, which is well inside
their accuracy. The head markers move from the rear face to the bottom face and
stay coplanar. The estimator becomes a translation solve. A pointed camera can
measure while it is pointed, because its direction is measured; the cost of
[27](#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)
and [28](#28-any-caller-may-point-the-camera-and-the-pose-pays) becomes
visibility and update time rather than a lost measurement.

2026-11-03

## Open questions

- The cleaning-head camera has no unobstructed position: a lower lens fouls,
  a higher lens meets a soffit or a deep reveal, a front lens meets the pane,
  and a rear lens looks past the brush
  ([the constraints](architecture.md#cameras-and-sensing-hardware)). The bottom
  mount clears the soffit but puts the lens in the water film and debris, and
  the mast stands in the centre of its view. Which arrangement resolves the
  dirty-lens and blocked-view cases: a low side camera outside the brush width
  with a shield and air wipe, a periscope or fibre from the brush edge, the
  existing elevated camera as the contact channel, or a mount that retracts
  when the head reaches the top of the pane? The answer changes
  [19](#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)
  and the head camera's mount.
- What are the section masses and strokes of the `4.5 kg` mast? P0 and P1 assume
  four `1.25 m` sections at `0.72`, `1.08`, `1.26`, and `1.44 kg` from the top
  down, which is the URDF tube proportion scaled to `4.5 kg`; a supplier
  breakdown replaces that assumption without reopening
  ([11](#11-the-mast-extends-sequentially)). The calculation counts the whole
  `4.5 kg` over those four sections, with no separate fixed boom, while the
  description carries a `2.25 kg` boom and `2.25 kg` of sections, so the
  calculation is the conservative split of the same total.
- What position error, orientation error, update rate, latency, measurement age,
  stopping distance, and fault-detection time does brush pose sensing have to
  hold before the marker experiment? The numbers become the pose channel's
  contract in [brush pose](brush-pose.md#what-the-channel-must-hold), and they
  are preregistered rather than relaxed after a failure. *Deferred (owner,
  2026-11-03):* the working table stands for the build, and the safety numbers
  are re-verified at P2 ([hardware todo](todo.md)), because a thesis does not
  need the contact loop's safety argument settled before the channel exists.
- Do two front outriggers give enough lateral support for a `6.5 m` mast in
  street-channelled wind
  ([02](#02-two-front-outriggers-support-mast-operation))? If not, rear support
  or a constrained mast yaw enters the baseline.
- The extension architecture is still open between pneumatic, internal cable, a
  manual carbon mast, and a hybrid
  ([04](#04-extension-is-chosen-on-the-whole-machine-not-on-mast-mass)). Does P0
  need it settled, or does the simulated mast stand in until a bench prototype?
- The packaging study reaches `21.8 kg` dry against the sub-`10 kg` requirement
  (`PHY-001`). Does the requirement move, or the design? A removable tank,
  cartridge exchange, less reserve water, a heavier base with defined handling,
  lower power, and different actuators are the levers on the design side.
- Is self-righting in P0 or P1 scope at all, or is it a P2 recovery capability
  the simulation only has to leave room for?

## Resolved questions

- Is the target the top of the glass at `5.5 m`, or must the first product cover
  raised-basement upper floors at `6.0` to `7.1 m`? The second needs about
  `7.2 m` of reach
  ([07](#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)).
  *Answered (study, 2026-10-30):* the target is a `5.5 m` head and a `0.75 m`
  sill, which the `6.5 m` mast covers with about `1 m` of margin; a
  raised-basement upper storey is out of scope and is excluded per pane by the
  job specification's reach check
  ([the reach study](research/computation/mast-reach-limits/README.md),
  [07](#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)).
- Does the head articulate? The face swings `73` degrees across the working
  elevation band and a fixed mounting covers about `20`, so either a passive
  swivel or a narrower working elevation band, and the swivel needs a retained
  angle tolerance if it stays
  ([07](#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)).
  *Answered (measured, 2026-11-01):* it does not. The tips lie on a convex bed
  of radius `0.127 m`, so the tangent point moves with the elevation and the
  load stays normal to the pane across the whole working elevation band; a
  measured run showed a flat face touching on one tuft row at the pane middle
  and bottom ([12](#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)).
- Is `0.15 m` the right centre-of-mass clearance? `0.10 m` opens full stroke
  from `38` degrees and `0.20 m` pushes it to `53`
  ([08](#08-full-stroke-is-available-only-at-the-top-of-the-working-elevation-band)).
  *Answered (measured, 2026-11-01):* the question no longer applies in metres.
  The gate is a tipping margin per support edge, quoted in `g`; `0.15 m` is its
  `0.10 g` form at full stroke and `0.43 g` at the cleaning pose
  ([13](#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).
- What compression does the cleaning pass target, and is the brush's `0.020 m`
  maximum a back-off or a fault? The pass presses until a tip is engaged and
  records `0.034 m` without refusing, so the answer changes
  [12](#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face) and the contact
  loop's compression target and limit.
- What yaw keeps the brush face in useful contact? The fixed head makes base yaw
  brush obliquity, and a wide pane's station width follows from that yaw; the
  answer changes [12](#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)
  and the station planner.
