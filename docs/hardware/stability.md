# Stability

An extended mast is a long lever on a light base. Stability is what keeps the
machine upright while the brush presses on glass, the wind pushes across the
narrow axis, the tank empties, and the legs take load on uneven ground.

This document owns the physical side: which movements are allowed together,
what the loads are, how the machine is supported, what it measures, and what it
weighs. The check that turns those inputs into an accepted or refused actuator
command is `runtime/features/stability/`, and the margin convention it uses is
[runtime stability ADR 01](../runtime/features/stability/ADR.md#01-stability-is-a-signed-moment-about-every-support-edge).

## Movement modes and interlocks

The machine uses explicit physical modes. They are separate from workflow state
and from who is in charge: a mode says which actuators may move, not what the
job is doing.

| Physical mode | Allowed movement | Required configuration |
| --- | --- | --- |
| `TRANSPORT` | no powered movement | mast detached or contracted and mechanically secured; disabled for vehicle transport |
| `MOBILITY` | chassis drive only | mast fully contracted and held at its validated elevated travel pose, head parked, yaw and elevation inhibited, support legs fully retracted, water off |
| `STABILIZING` | support-leg deployment and the measured pad preload only | chassis stopped, drive hold engaged, mast still in its mobility configuration |
| `MAST_OPERATION` | yaw, elevation, extension, and head motion | chassis drive inhibited, both front legs deployed, ground contact confirmed, required preload measured |
| `CONTROLLED_RECOVERY` | only the bounded movements selected for the active fault | chassis drive stays inhibited unless a specific recovery procedure allows it |
| `FAULT_LOCKOUT` | no powered movement except the separately validated emergency response | fault reason latched until the local reset and readiness checks pass |

### The elevated camera's pointing

The elevated camera's pan and tilt are actuators, and the physical mode decides
what pointing costs rather than whether it is allowed
([ADR 28](ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays)).
The camera turns inside its semisphere shell, and the shell is what the swept
envelope contains, so a turn inside it adds no volume. While the chassis moves
the camera points anywhere inside the envelope the narrow-passage rule already
validates.

Beside a pane the camera is held at home, because the
[brush pose](brush-pose.md) channel reads the markers from there. A deviation is
permitted under two bounds: a pointing window of about `1 s` that closes on its
own, and a threshold of half a horizontal field below which a turn would mostly
repeat the view and the pan and tilt do not move at all. The channel state is
unknown from the moment the window opens until the return is verified, and the
return completes before the next mast movement. With the mast extended the
machine stands close to the property, so the window bounds how long the
measurement is missing rather than granting a sweep.

Chassis driving and mast operation are mutually exclusive. The low-level
controller rejects a drive actuator command whenever any of these is true:

- mast extension is outside its contracted home range;
- mast elevation or yaw is outside the validated mobility window;
- the cleaning head is not parked in its travel position;
- a support leg is deployed, or is not positively confirmed retracted;
- the physical mode is not `MOBILITY`.

It rejects yaw, elevation, extension, and head motion until chassis speed is
zero, the drive hold is engaged, the robot has entered `STABILIZING` or
`MAST_OPERATION`, and the support checks have passed. The low-level controller
enforces this even when the robot agent, a remote supervisor, or a model-backed
policy proposal asks for something invalid.

The narrow-passage profile is not a seventh mode. It is a constrained profile
inside `MOBILITY` that keeps every mobility interlock and tightens speed,
acceleration, jerk, steering, proximity, and mast-sweep limits.

## Baseline stability

The baseline strategy is mechanical before it is computational:

- a low centre of gravity, with water and battery mass placed low;
- a wheelbase wide enough for the working envelope, and legs that widen it
  further before the mast operates;
- no chassis driving while the mast is extended or outside its validated
  travel pose, and no mast actuation while the chassis moves;
- interlocks on tilt, extension length, yaw and elevation angle, and tank fill;
- conservative limits short of the theoretical maximum reach.

Software never compensates for poor mechanical stability, and the machine never
needs a full tank to be safe. The design is checked at empty, half-full, and
full tank, with the hose connected and lightly pulled from the side, with the
mast retracted and extended, and with the brush in contact and with contact
lost.

The operating assumption is Dublin non-winter weather. That is a commercial
starting point, not a stability limit: mean and gust thresholds stay unmeasured
until a prototype is instrumented. The P0 design envelope is full extension to
`6 m/s` mean and `9 m/s` gust at the machine, reduced reach between `6` and
`10 m/s`, and refusal above `10 m/s`
([ADR 10](ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)).

## Wind and gust

Wind is a feasibility input, not a checkbox at the end. Dense Irish and UK
streets channel wind along the street, roughly parallel to the front elevation
and therefore across the robot's narrow axis. Direction, shielding, and
turbulence change around corners, gaps, roofs, and neighbouring buildings, so
one forecast wind speed is not enough.

For preliminary analysis the aerodynamic force on an area is
`F = 0.5 · rho · Cd · A · v²`, where `rho` is air density, `Cd` is the drag
coefficient, `A` is the projected area, and `v` is the relative wind speed.
Force scales with the square of speed, so a gust matters far more than its mean.
The calculation integrates distributed load and moment along the telescoping
sections and adds concentrated drag from the brush, the camera package and
enclosure, the hose and cable, and any other projected area at the mast tip. It
evaluates the wind vector against every edge of the support polygon, because
lateral wind can make roll about a side edge the limiting case rather than
forward pitch.

The load cases that must be represented:

- mean wind vector at the robot;
- gust amplitude, rise time, duration, and repetition;
- rapid direction change and lateral load reversal;
- street-channelled lateral flow and turbulent corner cases;
- projected area and drag uncertainty for every extension, yaw, and elevation
  pose;
- combined cases with slope, empty and full tank, brush contact and loss of
  contact, hose drag, and mast motion;
- sensor latency, filtering delay, stale measurement, under-reading, and
  disagreement between a wind estimate and the measured structural or support
  load.

Wind estimation prevents entry into an unsafe pose; direct support and mast load
measurement detects the disturbance that actually arrives. A weather forecast is
a planning input only. A handheld anemometer supports a pre-job check, and a
mast-mounted sensor has to justify its tip mass, water exposure, wall-flow bias,
and maintenance burden before it is used.

The response is staged and hysteretic, so gust noise does not flip the machine
between modes:

1. reduce permitted extension and mast speed as wind or load uncertainty, or the
   measured overturning moment, rises;
2. reject new extension and new cleaning passes above the pose-specific limit;
3. pause cleaning and follow a validated low-moment retraction or lowering
   trajectory before the emergency threshold;
4. enter fault lockout if measurements are stale, contradictory, or stay above
   the recovery envelope.

Losing brush contact during a wind event is a case the machine must survive, not
an escape from it. Retraction is not automatically safe either: its acceleration
and shifting mass must stay inside the predicted envelope through the whole
stopping and recovery trajectory.

Lateral wind and gusts are field-trial-blocking cases (`PHY-011`) across mast
extension, yaw, elevation, tank level, slope, and support. The simulator does
not need computational fluid dynamics for this: equivalent distributed mast
loads and concentrated head loads with realistic force profiles, timing,
direction, uncertainty, and actuator and sensor latency are sufficient. The
minimum matrix crosses the three mast mass cases and their extension-dependent
mass distribution; contracted, partial, and full extension; representative yaw
and elevation; wheels only, two front legs, and any wider support candidate; leg
angles and lengths across the provisional range; empty and full tank; level
ground and the allowed cross-slope; steady lateral wind, ramp gust, step gust,
repeated gust, direction reversal, and turbulent channelled flow; normal,
delayed, stale, under-reading, and contradictory sensing; cleaning contact,
sudden contact loss, mast motion, and commanded pause or retraction; and, where
the candidate exists, mast-tip thrust at nominal, partial, saturated, delayed,
mis-directed, and suddenly lost output. Each scenario checks support loads, the
side-edge margin, actuator loads, a mast deflection proxy, refusal behaviour,
warning timing, and whether the abort and retraction trajectory stays safe. A
failed case blocks the corresponding field-trial envelope until the mechanism,
support geometry, sensing, control, or limit changes.

## Support legs

Two front outriggers are the baseline support for mast operation. They carry the
forward support that resists the mast's overturning moment, and the chassis does
not drive while they are deployed. The rear wheels stay braked through a
validated drive hold.

The legs deploy symmetrically forward and outward rather than parallel to the
centreline, at roughly `30` to `45` degrees from the forward axis (`PHY-012`).
For a deployed length `L` at angle `theta`, forward reach is `L·cos(theta)` and
lateral spread per side is `L·sin(theta)`: `30` degrees favours forward support,
`45` degrees gives equal forward and lateral components. The final angle and
length come from the support polygon the wind and reach envelope needs, the leg
loads, the collision sweep, the ground, and the clearance available at the job
site.

They deploy fast, land on simple foot pads, confirm position positively, measure
support load directly, hold a measured preload before mast operation is enabled,
and keep detecting leg unloading or ground settlement. They are mechanically
robust on paving, grass, and gravel. A deployed leg locks: the screw is
self-locking and a spring-applied brake holds it, so the mast's support load
passes through the lock into the chassis rather than through the deployment
motor ([ADR 14](ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load)).
The motor's force ceiling is a deployment ceiling, and the foot's measured load
remains what the runtime and the stability evaluator read. Mast operation cannot
start unless both are deployed and carrying the required load; chassis drive
cannot start unless all legs are fully retracted.

The staged approach is: measure the wheels-only envelope on a restrained rig for
calculation calibration and limited bench work; validate mast operation with the
two front legs and the braked rear wheels; add wider or four-leg support only if
measured margin says the two legs and constrained yaw are not enough. Four-leg
support becomes a candidate when side load dominates, lateral wind exceeds the
roll margin from the front legs and rear wheels, the yaw range is large, the
robot must clean far to the side, or the ground is uneven enough that two legs
do not steady roll. If passage width, property obstacles, or leg kinematics
prevent enough lateral spread, the answer is constrained yaw and reach, or added
rear and side support, rather than a leg that cannot deploy.

### The deployed stance

Four wheels hold the chassis height and attitude. The legs are extra contacts
that must conform to that plane, so deploying them leaves the stance where it
is: it reinforces the stance the wheels already hold. The leg axis is pitched
`17.5°` below horizontal. Before the mount raise, reaching the `0.285 m` support
pose at the `0.497 m` front edge dragged the pad `60.4 mm` below the wheel
plane; the built mount now carries `50.4 mm` of that as mount height, so the
support pose leaves only the pad spring's `10.0 mm` preload compression. The
over-travel is absorbed by the mount and the pad spring, never by lifting the
chassis:

| Quantity | Value |
| --- | --- |
| First pad contact, corrected mount | `0.252 m` of extension |
| First pad contact, before the mount raise | `0.084 m` of extension |
| Pad drop below the wheel plane, before the mount raise | `60.4 mm` |
| Pad drop at the support pose, corrected mount | `10.0 mm` |
| Pad compression that carries the gate's `50 N` minimum | `10.0 mm` |
| Mount height above the built geometry | `50.4 mm` |
| Chassis rise, built mount, at the support pose | `17.2 mm` |
| Chassis rise, corrected mount, at the support pose | `2.1 mm` |
| Pitch, built mount, at the support pose | `4.75°` |
| Pitch, corrected mount, at the support pose | `0.54°` |

The residue at the corrected mount is the unlocked deployment servo yielding
under the pad load
([ADR 14](ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load)); the
deployed lock holds the pose and removes it, leaving the pad spring's own
compression.

That measurement retired the declared support load the cleaning path used to
feed the interlock. At the support pose the corrected mount carries `61.6 N` per
pad against the gate's `50 N` front minimum, and with the lock carrying the
load the runtime reads the measured load rather than a stand-in, which is what
[ADR 09](../simulation/hardware-definition/ADR.md#09-the-simulated-outrigger-locks-when-deployed)
requires.

The numbers above come from
[the stance derivation](../../scripts/numeric-derivation/hardware/stability/derive.py),
which measures them on the machine's component list, refuses to run if the
built mechanism does not add up to it, and checks that the built legs carry
ADR 16's mount raise. Rerun it when the leg geometry, the pad spring, the mount
height, or a component mass changes.

They are the **stub's** numbers. The leg in the mechanism is a `0.3 m` stroke
at `17.5°` with a cylinder foot and an `80 × 80 × 60 mm` compliant pad, chosen
when the MuJoCo backend was built; its material, section, stroke, angle, foot,
and compliance are open, and carbon fibre is preferred over steel because the
leg does not need mass. The stance acceptance and the `50 N` preload survive a
redesign; the mount correction, the drop, and the first-contact distance do not.
The leg is an owner action in [the hardware todo](todo.md).

Anchoring the chassis changes the failure, not the geometry. With a weld from
the chassis to the world frame the over-travel cannot lift it, so the same
`60.4 mm` becomes pad contact force instead: `548 N` across the two pads at the
support pose in this measurement, about `1.4` times the machine's own weight.
That number is a property of the anchor and the rigid pad, not of the support
the machine needs.

## Stability sensing

The chassis tilt is decided rather than candidate: a six-axis inertial sensor
reports the gravity direction in the chassis frame within `0.1 s`
([ADR 17](ADR.md#17-the-machine-measures-its-own-tilt)). It is the first
measurement the gate needs, because every margin below is a function of which
way gravity points in the chassis frame, and assuming level is a claim about a
stance the machine has no way to check. The plan uses the measured attitude to
solve a target in the world frame into joint angles and to place the stroke; the
terrain
slope stays the prior for choosing the working position, before the legs are on
the ground.

A multi-axis force and torque sensor directly under the mast fits a test rig and
is not assumed to fit the production turret. The candidate measurements, in the
order they earn their place:

1. direct load sensing at the front feet and at selected wheel or axle supports,
   which shows support unloading and lets the centre of pressure be estimated;
2. elevation-actuator force from an inline load cell, an instrumented clevis
   pin, or calibrated actuator current, which with the elevation geometry
   estimates a major part of the mast-base moment;
3. strain gauges on a deliberately defined mast bracket, trunnion support, or
   narrow structural load path, which cost little volume but need calibration,
   temperature compensation, waterproofing, and protection from assembly
   preload;
4. an instrumented trunnion or pivot pin, which can replace an existing pin and
   may need pivot reaction as well as actuator force to reconstruct the complete
   external moment;
5. a multi-axis force and torque sensor or instrumented turret plate for
   prototype correlation where packaging and budget allow.

The safety decision does not need one sensor called "mast moment". It combines
support loads, actuator force, mast geometry, inertial tilt, and the mass
parameters. Temporary strain instrumentation around the mast mount is worth
keeping on the early prototype to check the calculation, even when it leaves the
production design.

## The mass and stability calculation

The engineering deliverable is one parameterised calculation backed by a
component mass budget, seeded from the existing chassis geometry, CAD, quoted
platform data, and recorded component parameters, with every undocumented value
either imported from earlier material or measured.

It represents:

- every support polygon: wheels, wheels with front legs, and any later wider
  arrangement;
- component mass and centre of mass, with the telescoping mast sections tracked
  separately;
- the `1.5 kg` unpowered reference and the `4.5 kg` design mast, each with its
  own extension-dependent mass distribution rather than a single point mass, and
  each extending its lightest section first
  ([ADR 11](ADR.md#11-the-mast-extends-sequentially));
- the brush at `350 g` nominal and `500 g` conservative until measured, the head
  camera package as a separate tip parameter, and the remaining head mass from
  compliance hardware, fittings, sensors, local hose and cable, and retained
  water, summed into the complete moving head;
- extension, yaw, elevation, and horizontal wall stand-off;
- elevation cases across the `30°` to `80°` working elevation band and the `75°`
  mobility pose, with the stroke each angle allows, including forward pitch
  moment, raised centre of mass, and roll margin across a slope;
- empty, half-full, and full tank, with an allowance for slosh;
- chassis slope and acceleration in mobility;
- the narrow-passage cases: mast attached and detached, cross-slope, one wheel
  raised at a drain or paving edge, braking and reversing, and overhang contact
  or snag;
- brush contact force, distributed and tip aerodynamic load, mean and gust wind
  vectors, hose drag, and other external loads;
- optional mast-tip thrust magnitude, direction, application point, unit mass
  and drag, power, control latency, and failure behaviour;
- sensor and parameter uncertainty.

For each configuration and proposed movement it computes the restoring and
overturning moment about every support edge, identifies the limiting edge, and
produces a signed margin. Brush contact with the building is not required to
keep the margin positive: losing contact is a safe load case.

### The stroke limit by elevation

The permitted stroke falls as the mast comes down, because the forward offset of
the mast grows as `cos θ` while the support line does not. The criterion is a
tipping margin per support edge, quoted as the horizontal acceleration the pose
can absorb, `g·d/h`, and the front edge's requirement is `0.10 g`
([ADR 13](ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).
`0.15 m` inside the front line is that requirement's form at full stroke. On the
machine's component list the full `5 m` is available from about `55°` above the
ground, falling to `3.92 m` at the bottom of the working elevation band
([ADR 08](ADR.md#08-full-stroke-is-available-only-at-the-top-of-the-working-elevation-band)).
The curve is regenerated from the same parameters the gate reads, so the stroke
a pose may use and the margin that pose is refused on describe one machine. The
reach study's table is the earlier arithmetic on the study's `21.8 kg` chassis:
it is `0.31 m` more permissive at `30°`, which is the tank centre and a trim the
study draws with the legs stowed. [The reach
study](research/computation/mast-reach-limits/README.md) keeps both columns.

The mass and centre-of-mass side of this calculation is one list of components
([ADR 18](ADR.md#18-one-component-list-carries-the-machines-mass)): the study's
twenty-seven parts plus the swivels, the elevated camera, and the stabilizer
build the study does not describe, `22.773 kg` dry at `(-7, 0, -11) mm` in the
chassis frame with the legs deployed, and `32.753 kg` at full tank. It is static
point-mass arithmetic: it excludes suspension, acceleration, slope, hose drag,
wind, slosh transients, brush contact, structural deflection, and measured
support reactions. The complete assumption set and the reproducible outputs are
in [the study](research/computation/base-internal-mass-layout/README.md).

## Mast-tip thrust

A propeller or other thrust unit near the upper end of the mast is a hypothesis,
not a stability source. In an idealised calculation a force at the tip acts
through a long moment arm: an upward component could unload forward pitch, and a
lateral component could oppose wind-induced roll or mast deflection. Whether the
installed system helps at all is unknown once its mass, projected area,
vibration, power, response, and failure behaviour are included.

The baseline architecture therefore does not depend on it, and the commercial
envelope must stay stable with thrust disabled. An extended, thrust-assisted
envelope is investigated only if the support polygon keeps a positive failure
margin long enough for a validated stop, lower, and retract response after a
sudden loss of thrust, and active thrust is never the only thing preventing an
unrecoverable tip. Loss of thrust telemetry, freshness, power margin, or
direction authority blocks entry into the assisted envelope and triggers the
validated recovery trajectory.

If it is tested at all, the first article is a guarded or ducted unit below or
behind the head, with its thrust vector and airflow kept away from the glass,
water jets, camera view, hose, gutters, cables, and people. Fixed upward assist
is mechanically simpler; lateral or combined assist needs several units or a
validated vectoring mechanism. The measurement is the complete installed
behaviour: installed mass, thrust vector, force against power, response time,
vibration, mast deflection, and net base and support moment, compared against
longer or wider legs, four-point support, reduced reach, and a lighter mast.
Free air thrust alone proves nothing.

## Self-righting

Using the mast to push the machine back upright after a sideways fall is a
plausible recovery idea and is not assumed.

It requires fall orientation from the inertial unit, no emergency stop blocking
motion, the mast and head confirmed not trapped under the machine, no person
near, a slow bounded recovery motion, and a stop whenever actuator current,
tilt, or motion departs from the expected recovery profile.

The structure has to tolerate self-righting loads, the cleaning head is not the
primary load-bearing contact unless designed for it, and sacrificial bumpers or
side skids may be needed. Self-righting is tested on soft and hard ground
separately.

It is useful field robustness, and preventing a tip-over remains the higher
priority.
