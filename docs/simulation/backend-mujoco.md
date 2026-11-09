# The MuJoCo backend

MuJoCo is the P0 simulator backend
([simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
It owns reset, stepping, and simulation time behind the simulator-neutral
contracts in [the architecture](architecture.md), and it is where a P0 job runs.

The package now exists at `src/robot_cleaner/simulation/mujoco/`, `mujoco` is
the locked `mujoco` extra, and it builds the canonical URDF and a generated
`ResidentialSceneSpec` into one physics description that resets settled, steps
at the fixed tick, and returns a measured runtime state snapshot each tick. The
measurement that justified the choice, and its own limits, are in
[the CPU benchmark](experiments/2026-10-29-mujoco-cpu-benchmark.md). What is
implemented and what is still open is recorded in
[the MuJoCo implementation report](../../plans/oct-31/mujoco-implementation-report.md).

The interactive drive entry point is
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`.
It drives the MuJoCo session through `RuntimeController` with the existing `w`,
`a`, `s`, `d`, stop, and quit keys, and `--scripted` replays the same keys on a
tick schedule for a recording. The whole-window cleaning entry point is
`scripts/manual-verification/policy/features/cleaning/clean_window.py`; its plan
is plotted by `plot_window_plan.py` and animated brush-first by
`preview_window_cleaning.py`, both beside it. The animation is regenerated on
request and is a generated output, not a checked-in document: it writes a GIF or
MP4 under `artifacts/verification/`.

`--viewer` opens the window implemented in `simulation/mujoco/viewer.py`. It is
both the input adapter and the presentation adapter: keys are held rather than
stepped, so `w` drives while it is held, and the image refreshes on exactly `30`
of every `100` mechanism ticks
([timing](simulation-loop/timing.md#two-rates)). The camera tracks the chassis
from behind its heading; the left button orbits and the wheel zooms. Every frame
carries a controls legend in the bottom-left corner, and `H` expands or hides
it, so the window says how to work the machine without reading the script. Cast
shadows are off by default and `--shadows` turns them on: the classic renderer
self-shadows the terrain heightfield into a fine speckle that reads as a broken
texture, and shadows are a review aid rather than a simulated quantity.
Closing the window quits, and `--scripted --viewer` watches the scripted key
schedule without taking keys from it. Presentation is optional in the strongest
sense: the simulation, the runtime, and a recording are identical with the
window open or closed, so the test tier never opens one, and reviewing the
window stays an owner action.

**Every rendered frame marks active contacts.** `MuJoCoEnvironment.render_rgb`
builds its renderer with MuJoCo's `mjVIS_CONTACTPOINT` flag on, so each active
contact draws a marker and its contact-frame arrows over the scene. The marking
is a review aid, not simulated geometry: it enters no mechanism description,
changes no measurement, and resets, steps, and renders the same with it on. It
is on in recordings as well as in the window, so a marker that appears at the
brush is an active contact at that place, and its disappearance is the contact
ending. Read a yellow cluster there as a contact marker; the scene never draws
one.

**A rendered frame draws one geometry per part, and it is the one that
collides.** MuJoCo's URDF import turns a part's `<visual>` and `<collision>`
elements into two geoms, the visible one in group `1` and the collision one in
group `0`, and the renderer draws both. For the mast they are the same box: the
boom's two both have a `0.0525 m` half width and the first telescope section's
both `0.0425 m`. The import gives the collision geom a different colour, though
— the first section's visible box is `(0.28, 0.31, 0.35)` and its collision box
`(0.35, 0.39, 0.44)` — so the frame held two coincident faces in two colours and
left the depth test to choose each pixel. The winner follows the view, so the
telescope read as a mast breaking into blocks at every joint.

A part whose contact shape is the part itself carries one geom that both draws
and collides. The group decides what is drawn and `contype` and `conaffinity`
decide what collides, and one geom can do both. The mast, the cleaning head's
carrier, every camera housing, and the two rods that carry the cleaning-head
camera are that case: rigid parts whose only detail is a material, so the build
keeps one geom per part and gives it the visible material. The carrier is built
by the backend rather than the description, and the mesh it builds is the one
that both draws and collides. Two contact boxes were not the part they stood
for: the first telescope section's stopped `50 mm` short at each end and the
trunnion's `50 mm` below its top, both to clear a self-contact the filter
already prevents. They are the part now, and the outrigger leg's contact box no
longer stands `2.5 mm` proud on each side of the leg. A part draws a second geom
only where the visible detail cannot be a contact shape. The lens is the
example: it stands `9 mm` proud of the camera housing, so it is drawn without
collision, and the housing behind it is what collides. The visible detail may
overlap a scene member by that `9 mm`, and the mechanism review bounds the
overlap. A support that reaches away from the part it carries is not such a
detail: the cleaning-head camera's rods are drawn where they collide, so a wall
that stops the camera is a wall the frame reports.

A hidden box standing in for a rigid part is the same defect as a coincident
twin. The head used to carry the retired flat head's `0.11 × 0.42 × 0.14 m` box
and a backing plate at `x = 0.075` in front of the `0.0508 m` carrier. Both
reached past the carrier into the bristle bed, so at a window's head they met
the proud frame before the tufts met the glass and the brush stopped short of
the pane. The description now carries no head primitive; the drawn carrier is
the contact.

A collision shape that no product part carries is a solver device, and it
belongs in group `3`, which the renderer skips by default, rather than group
`0`, which every frame draws. The brush is the worked example: its forty contact
spheres are group `3` and the bed drawn over them in group `1` is their
envelope, so the brush a reviewer watches is the geometry the solver touches.
The elevation stop block and sphere are the other two devices, and both are
group `3`.

**Verification.** `tests/mujoco/simulation/mujoco/test_review_frame_shells.py`
requires no body to draw two geometries at one pose, requires the mast sections,
the brush carrier, every camera housing, and the cleaning-head camera's support
rods to draw a geometry that collides, requires every contact-only geometry to
sit inside the drawn part it stands for, and requires each solver device — the
tuft spheres and the elevation stop pair — to be group `3`. The build with the
merge disabled carries `17` coincident drawn pairs, so the first check refuses
that frame.

**A telescope's bending limit is the clearance of its overlap.** The four upper
passive stations sit at the exit of the tube below, so each station's hinge is
inside the tube its section slides out of. Every control tick the backend sets
that joint's range to `asin(clearance / overlap)` from the measured slide:
`0.30` to `0.40°` with the sections stacked, `2.15°` fully extended. Without the
bound the fixed `0.20 rad` limit let a bent section put its wall `73` to
`108 mm` outside the tube below at a `0.10 rad` kink, where the clearance is
`7.5 mm`. The mechanism's exit was the other half: with the hinge at the
section's foot, the emerging tube's axis missed the exit point by `0.24` to
`3.64 mm`; with the hinge at the exit it misses by `0.00 mm` at every extension.

**Verification.** `tests/mujoco/simulation/mujoco/mast/test_mast_hinge_limit.py`
requires the limit to be the clearance angle at six extensions, requires a
stacked section to be stiffer than an extended one, and requires no section's
wall to leave the tube below at the limit. A `0.20 rad` kink on the same
mechanism is the failure case the last check refuses.

**The plan review view draws the planned strokes and never the mechanism.**
`view_window_plan.py` opens the compiled scene in the viewer, and
`clean_window.py --viewer` draws the same strokes in the window that follows the
run. Each stroke is one thin box on its region's face, coloured by its phase;
the next five uncredited strokes — the reward window — are drawn opaque, the
rest of the uncredited plan is dimmed, and a credited stroke dims further.

The two entry points carry the boxes differently, for one reason: a static plan
can be compiled, and a live run's plan cannot. The plan-only view compiles its
boxes into the machine's scene in `REVIEW_GEOM_GROUP` (`3`), a visual group with
no collision, so the viewer's own Rendering panel shows and hides the plan with
its geom-group controls; the plan is on when the window opens. The run's viewer
appends the boxes to its scene on the frame that shows them, so they follow a
run that credits a stroke without rebuilding the mechanism. Both are
presentation only: no collision, no mass, no effect on a step, and no plan box
changes a measurement. `ReviewBox` in `src/robot_cleaner/simulation/models.py`
carries the box's centre, orientation, half extents, and colour;
`build_mujoco_backend(review_boxes=...)` compiles them and
`simulation/mujoco/viewer.py` appends them. The camera that shows the plan
stands outside the pane and looks back along its normal. MuJoCo's azimuth names
the direction the camera looks, not the side it stands on, so passing the normal
itself puts the view inside the house, where the glass hides the plan.

**Mast operation draws the applied point against the measured one.** While the
machine is in `MAST_OPERATION` the window draws two spheres at the head: a
yellow one at the rigid kinematics' brush point for the *applied* pose, the one
the servos are chasing, and a smaller red one at the mean of the tuft tips,
which is measured. The gap between them is the lead of the applied pose plus
what the rigid kinematics does not know: the boom's deflection, the base
settling, and the distance between the pose the kinematics were measured at and
the pose they are asked about. In free space the gap stays inside the lead bound
([runtime ADR 04](../runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)).
A gap that reaches the bound and stays there is a blocked mast axis, and the
readout names it. Drawing the applied pose against the measured one is what
makes a wound-up mast velocity command visible instead of inferred.
`ReviewMarker` carries a centre, a radius, and a colour;
`simulation/mujoco/viewer.py` builds the pair from `simulation/models.py` and
appends it to the frame that shows it. They are presentation only, like a plan
box: no collision, no mass, no effect on a step. Manual driving shows them in
mast mode and nowhere else, so the mobility view is not littered with a marker
that means nothing there.

Appearance in the window comes from the declared `MountingSurfaceMaterial`
through the material table in `infrastructure/rendering/appearance.py`, and from
nothing else. It is not read from the semantic id or the interaction role:
matching the letters of `pane` inside `panel` drew every fence and gate panel as
translucent glass, and making everything the solver skips partly transparent
turned roofs, curtains, and soiled-pane overlays into glass too. Glass is the
one built thing drawn translucent, and a soiled film shows the pane it covers.

## What it builds from

**The robot comes from the canonical URDF.** `p0_robot.urdf` is loaded through
`mujoco.MjSpec` and everything MuJoCo needs beyond it is added at MuJoCo
model-build time: a free base on the chassis, velocity actuators on the four
wheels, position actuators on mast yaw, mast elevation, the four extension
joints, and both outriggers, and the passive stiffness and damping of the
elastic mast. URDF is an import format for MuJoCo, not its native one: the
parser accepts a subset and does not schema-check it, so the URDF stays the
single description of the robot and no second, hand-maintained MJCF is written
([hardware-definition ADR 01](hardware-definition/ADR.md#01-the-robot-is-described-in-urdf)).

The benchmark's robot description built this way had 53 velocity degrees of
freedom, and 91 with the 26-segment reduced beam in place of the mast. The robot
collided with the scene and not with itself, because the overlapping telescope
sections otherwise generate contact inside the mechanism.

**The scene comes from `ResidentialSceneSpec`.** The backend compiles the same
neutral data the generator produces; the OpenUSD stage is its render, not its
physics input
([simulation ADR 07](ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).

One scene object per semantic id becomes one MuJoCo entity:

| Neutral geometry | MuJoCo representation |
| --- | --- |
| the scene's one terrain height map | a native `hfield` |
| `BoxGeometry` and vegetation bounds | native boxes |
| gable and hip prisms | convex meshes, where the convex hull is exact |
| `DYNAMIC_RIGID` clutter | free bodies |
| `KINEMATIC_VISUAL` scene objects | geoms with collision disabled |

Imported O7 and O8 assets join the same path: they are loaded from the prepared
asset store and attached to the entity their semantic id names, so the runtime
scene and the review render do not diverge by asset set. The two derivations are
compared by a bounds check per semantic id; a review image that shows geometry
the solver did not use is a defect in the review image, not a simulation result.

Building from the OpenUSD stage instead is the recorded fallback in
[simulation ADR 07](ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render);
it would require the exporter to author `UsdPhysics` and `mjcPhysics`.

**The physics substep is at most 2 ms, under a `0.01 s` control tick.** The
benchmark measured 4.5 to 15 times real time with the brush in contact at 2,
3.3, and 5 ms steps, and the 26-segment reduced beam diverged at 3.3 ms. The
`2 ms` ceiling comes from that, together with
[hardware-definition ADR 03](hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam).
It bounds the substep, not the mechanism and safety rate: the backend takes five
substeps inside each `0.01 s` tick, so control, safety, and presentation keep
the rates [timing](simulation-loop/timing.md) defines
([simulation ADR 09](ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it)).

## Scene contact is not configured

A `STATIC_COLLIDABLE` scene geom takes `contact_solref` and `contact_solimp`
from the material table in `simulation/scene/infrastructure/materials.py`. Those
two fields should not be there. Their values were MuJoCo's own defaults copied
into a simulator-neutral data model: `solimp = (0.9, 0.95, 0.001, 0.5, 2.0)` is
exactly the default, and the copy of `solref` flipped its sign, from the default
`(0.02, 1.0)` to `(-0.02, -1.0)`. A negative pair is the direct form, stiffness
and damping, so the table declared `0.02 N/m` and `1 N·s/m`. Every scene box
behaved as if it had no collision: a `1 kg` sphere falls through a plane
carrying that pair and reaches `5.09 m` below it in `4.0 s` of simulated time.
Measured on seed `801` with `clean_window`: the cleaning head pressed `24.1 mm`
into a window-frame member, the outrigger leg sat `70.9 mm` inside a scene
member, and the bicycle rested `149.9 mm` into one.

The fix is deletion, not a new revision with better numbers. `MaterialPhysics`
keeps the quantities the scene actually knows — friction and density — and the
backend leaves MuJoCo's default contact in place. That
default is the soft pair the table meant to write: the same `1 kg` sphere rests
on it at `0.37 mm` penetration. Solver softness is a backend setting. Carrying
it per material turns every material into a place to tune the solver, and it
lets a simulator-neutral table drift from the simulator it describes. The one
part that declares its own contact pair is the brush, because its compliance is
a mechanism requirement rather than a solver preference
([hardware-definition ADR 10](hardware-definition/ADR.md#10-the-brush-owns-its-contact-stiffness)).

Two geoms do not resolve their pair by taking either one alone: two
time-constant pairs are averaged, a direct pair beats a time-constant pair, and
two direct pairs take the stiffer. A contact that must be stiffer than the
default therefore gives its own geom a higher `geom_priority`; the wheel
prototype below uses the same rule for friction.

**Verification.** `tests/mujoco/simulation/mujoco/test_scene_contact.py` refuses
a material table that declares contact softness, requires every generated
`STATIC_COLLIDABLE` geom to carry the solver default, and drives the brush `0`,
`20`, and `100 mm` past the exterior pane face and requires the head and the
tuft's outer face to stay outside the pane. The `contact_solref` run above is
the failure case the third check would have caught.

## Wheel traction

MuJoCo's contact uses one friction coefficient for both tangent directions. A
four-wheel skid steer needs the opposite: the patch grips along its rolling
direction and gives way sideways, and that difference is the mechanism by which
it turns. With an isotropic `μ = 1.0` the cone spends itself opposing the turn
and produces no drive torque, so a `0.30 rad/s` target reaches `2.2°/s` against
the `18°/s` that `1.5 rad` in `5.0 s` needs. Instrumenting the contacts during a
commanded spin puts the loss in the friction rather than the drive: all four
wheels touch, they reach their `±0.825 rad/s` targets, the servo uses under
`1 N·m` of its `35 N·m`, the yaw inertia is `1.32 kg·m²`, and the net yaw moment
from the contacts stays inside `±4 N·m`. The measured rate tracks wheel slip
instead: `2.2`, `5.7`, `13.1`, and `29.7°/s` at `1`, `2`, `4`, and `8` times the
kinematic wheel rate.

A tyre force would take that back from the contact solver. It was prototyped and
is not part of the backend: the curve and the in-place pivot break into a
`-2.7 rad/s` transient, and the force law needs a `0.5 ms` substep. The
simulated drive is differential with a swivelling front pair instead
([hardware-definition ADR 06](hardware-definition/ADR.md#06-the-simulated-drive-is-differential-with-a-swivelling-front-pair)).

The built mechanism drives only the rear pair. The front pair is a passive
caster with a `0.04 m` trail and a `0.63 m` track against the rear `0.55 m`, so
the swinging tyre clears the chassis side, and every wheel is built with a
rounded tread ellipsoid of the same radius and width in place of the flat
cylinder. The
rounded contact is what lets the turn through: a line contact across the tyre
scrubs a resisting moment, while a point contact does not. At seed `41` on the
flat plane, `0.15 m/s` with `+0.30 rad/s` reaches `1.479 rad` in `5.0 s`, and
`0.20 m/s` for `2.0 s` travels `0.402 m`. The wheel target is walked toward its
actuator command at `10 rad/s^2`, so the first tick does not pitch the rigid
chassis enough to lift a caster. The backend uses neither the tyre force nor a
yaw-rate loop. The two swivel joints are not in the snapshot and no actuator
command carries their angle, so the angular velocity the backend realizes is
only the rear-wheel differential. Once the caster trails, the chassis reaches
the target: at seed `41` on the flat plane, `0.20 m/s` with
`0.30 rad/s` turns `0.611 rad` in `2.0 s`, `0.306 rad/s`. A change of steering
is not steady. The caster is still swinging, and its lateral force turns the
chassis as well as the differential, so the first `0.3 s` of a turn peaks at
`0.655 rad/s` and a yaw reversal at speed peaks at `0.73 rad/s`.

The wheel-target ramp is the other half. Each rear wheel walks toward its own
setpoint at `10 rad/s^2`, so a request that reverses both the linear and the
angular target keeps the old differential for about `0.4 s`. After `2.0 s` of
`W`+`D`, a `0.2 s` `S`+`A` turns the chassis `0.057 rad` further right, exactly
as `S`+`D` does, and a `0.4 s` one still turns right; only a held key turns
left. A held key steers close to its target, a tap or a quick reverse-turn does
not, and neither is a function of the current keys alone. The caster angle is a
hidden condition the field technician cannot see, and a policy that reverses and
turns meets the same `0.4 s` of the old yaw sign. The wheel-motion acceptance
measures a `2.0 s` displacement and a `5.0 s` heading, so it does not see
either transient. The sequences and their measurements are in
[the caster experiment](experiments/2026-11-03-caster-yaw-transient.md).

What the prototype did verify is worth keeping for the day the product drive has
to be represented:

- **A frictionless wheel contact that still carries load.** Setting
  `geom_priority = 1` and `friction = [0, 0, 0]` on the tyre cylinders makes the
  resolved contact friction zero and leaves the normal force unchanged, `11.8`
  to `17.3 N` per contact point before and after, because the higher-priority
  geom's parameters win over the ground's. The wheels then carry weight and
  nothing else.
- **Force injected at the contact every substep.** `data.xfrc_applied` on the
  wheel body takes the tyre wrench. As a check, `5 N·m` on the chassis for
  `0.1 s` produced `0.35 rad/s`, which matches the measured `1.32 kg·m²`.

The force calculation reads each wheel's contact point, normal force, and
velocity from the solver, splits the velocity into rolling and sideways
components, and returns longitudinal and lateral force from slip ratio and slip
angle, inside one friction ellipse of `μ·N`. Reading the normal force from the
contact instead of modelling suspension means load transfer, slopes, and a wheel
leaving the ground need no separate treatment. The wheel velocity servo stays as
it is: the tyre force resists it, which is what gives a wheel its slip.

Two consequences would belong to that force rather than to its tuning. A steady
pivot needs longitudinal slip of `ω·a²/b` on top of the kinematic `ω·b`, where
`a` is the half wheelbase and `b` the half track, so even a correct tyre turns
at about `1.6` times the kinematic wheel rate rather than exactly it. The
commanded angular velocity would therefore be a target, and a yaw-rate loop
setting the wheel differential from the measured yaw rate is what makes the
achieved rate match it on any ground.

Four implementation facts belong with this and are easy to rediscover at cost.
MuJoCo orders every 6D quantity rotationally first, so `mj_objectVelocity`
returns `[angular, linear]`; reading it the other way feeds a wheel's own spin
back as sideways slip. `data.xfrc_applied` is `[force, torque]` and is applied
at the body frame origin, so the moment arm to the contact point is added by
hand. At a `2 ms` substep the force law is stiff: the URDF wheel's
`0.0033 kg·m²` inertia needs either a reflected gearbox inertia or a `0.5 ms`
tyre substep, and the wheel contacts want a `0.05 s` `solref` time constant,
because a rigid wheel on a rigid chassis has an undamped roll mode that a
lateral force at ground level excites. Finally, a reset must settle *with* the
tyre force on, because the stock settle leaves the robot rocking on two wheels
and the first force application then reads a load that is not there.

If that force is built, it lives with the mechanism in
`src/robot_cleaner/simulation/mujoco/` with its parameters beside the wheel
dimensions in `models.py`. The wheel-driven travel case in
[hardware-definition/testing.md](hardware-definition/testing.md#wheel-contact-moves-the-chassis)
is what measures whichever drive is in place.

## What it owns

- **Reset.** The scene is created once, reset to the validated spawn and the
  declared initial joint, mast, and outrigger values, and then settled. A
  settled reset is part of the contract, not a convenience: the scene loading
  stage hands over a scene whose measured planar and angular speeds are inside
  the recorded bounds.
- **Stepping.** Simulation time advances only when the caller asks for steps.
  One actuator command does not step the scene by itself, and no wall-clock
  delay advances a job. A mast pose command installs a setpoint, and each step
  walks the applied pose toward it at the declared axis rates — `0.30 rad/s`
  yaw, `0.20 rad/s` elevation, `0.60 m/s` extension — so an actuator command
  cannot demand a displacement the servo has to deliver in one tick. Mast
  velocity and mast pose commands are answered against the measured joints. Both
  kinds drive position servos, so both become a joint-space setpoint on every
  tick: a mast pose command names that setpoint, and a mast velocity command is
  integrated into it at the declared axis rates. The setpoint is what the servos
  chase and what the yellow sphere draws, so a mast velocity command can leave a
  lead just as a mast pose command can. A mast velocity command is bounded
  against the measured pose, not against the pose an earlier actuator command
  asked for, so a direction solved from the brush's measured forward kinematics
  cannot accumulate into a lead the active operator cannot see. The applied pose
  keeps at most a bounded lead over the measured one — `0.2 s` of travel at each
  axis's maximum rate, `0.12 m` extension, `0.04 rad` elevation, `0.06 rad` yaw
  — and an axis that reaches that lead stops gaining it instead of running on to
  the joint travel. A mast pose command's setpoint may lie farther away; the
  applied pose stops at the bound until the arm catches up. A blocked mast axis
  is reported in the readout and in the application log, and reporting it does
  not take control away, so the active operator can back off. The same blocked
  axis is driven at the declared effort bound in
  [`MastGuardrailParameters`](hardware-definition/data-models.md#mastguardrailparameters),
  not at the actuator's own limit, so an obstruction stops the mast instead of
  bending it. The bound carries the brush contact a cleaning pass needs and
  stays below the force that damages the glass, seal, or frame, and it is one
  number for every operator. It is `10 N` soft and `20 N` hard, with `0.006 m`
  and `0.012 m` deepest-tuft backstops, and it is
  [the mast guardrail](../runtime/features/mast-guardrail/README.md) that reads
  it. The same guard holds a step that would enter a non-target scene object,
  with `0.10 m` to a general wall and `0.010 m` to a window-owned return. The
  elastic-mast deflection fault is not this bound: it is confirmed over `0.25`
  simulated seconds ([timing](simulation-loop/timing.md)), which is longer than
  the bend a person sees. The lead belongs to the push. While an actuator
  command keeps pushing an axis in the same direction, the applied pose is never
  pulled back toward the measurement, so a held mast still does not follow
  gravity sag. When a push that reached the lead ends or reverses, the applied
  pose is re-based onto the measurement at that step: letting go stops the
  press, and a reversal moves the joint from the next tick instead of spending
  the lead first. A lead short of the bound is tracking lag, not a press, and
  the ordinary ramp already returns it, so a path that turns around mid-stroke
  keeps the contact its setpoint asks for. Re-basing moves the applied pose
  toward the joints, so it never asks a joint for a displacement in one tick,
  and the ramp out of the new direction is unchanged
  ([runtime ADR 04](../runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)).
  A mast pose command that keeps pushing keeps its lead, because it is still
  asking to go there. A mast pose command counts as reached only when the
  measured joints are within their axis's arrival tolerance of the setpoint —
  `5 mm` in extension, `0.03 rad` in elevation, and `0.005 rad` in yaw, all
  measured from the loaded servo — not when the setpoint itself has finished
  ramping. The four extension joints are sequenced against their measured
  travel: a section below one that has not arrived at its own setpoint holds its
  last commanded travel, so a tip stopped by a blocker cannot spend the lower
  strokes. A stationary mast does not back-drive, so after that one re-base a
  held axis keeps the setpoint it was given and does not adopt the measured pose
  on every tick. Each end of the working elevation band is the linear actuator's
  stroke end: a block on the trunnion meets a sphere on the boom at `0.18` and
  at `1.047 rad`, and the joint limit is stiff as a backstop
  ([hardware ADR 15](../hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band)).
  Both ends use a `2 ×` substep reference, so a faulted or unpowered axis rests
  on a unilateral support instead of following gravity past it. Measured at the
  top end: `0.006 rad` overshoot at `50 N·m`, `0.032 rad` at `200 N·m`, and
  `0.094 rad` at `500 N·m`; at the bottom end: `0.004`, `0.020`, and `0.081 rad`
  for the same moments. The pairs do not touch anywhere in the working elevation
  band.
- **The mast guardrail.** The adapter calls `MastGuardrail.evaluate` after the
  applied pose is advanced and before the servo targets are written. The mast
  guardrail reads the measured pose, the per-axis head step, the boom sweep, the
  head box, the precomputed mast guardrail keep-out volume set, and the measured
  contact force, and it returns the pose the adapter may apply. It tests the
  mast guardrail keep-out check before the press, applies the safe axis subset,
  holds the entering or pressing axes at the measured joint, and reports the
  status and the named scene object. The adapter supplies the body poses at the
  measured pose and after each axis alone, so the mast guardrail needs no
  kinematics. The mast guardrail keep-out volume set is built when the work area
  is installed; the step does not walk the scene graph. `PRESS_HARD` maps to
  `BRUSH_CONTACT_FORCE_LIMIT`; the adapter's measured non-target contact records
  `PROPERTY_CONTACT` as a warning; `KEEP_OUT` and `PRESS_SOFT` are clamps
  reported to the executing layer. The flow is in
  [the mast guardrail architecture](../runtime/features/mast-guardrail/architecture.md).
- **Simulation time.** Every `SimulationRuntimeStateSnapshot` carries the step
  index and the simulation timestamp, and every fault carries the simulation
  time at which it was raised. The two-rate split is in
  [timing](simulation-loop/timing.md).
- **Measurement.** Contact on each wheel and each outrigger foot, chassis pose
  and velocity, the measured chassis tilt, joint positions, limits, and efforts,
  brush compression, and mast deflection are read from the solver and returned
  as measured values. The snapshot carries the applied mast pose beside the
  measured joints, so the lead and a blocked mast axis are readable from any
  step. A three-axis accelerometer and gyroscope rigid to the
  chassis feed a complementary filter; the snapshot carries the resulting roll,
  pitch, and the simulation time of the sample, not the simulator's body matrix
  ([hardware ADR 17](../hardware/ADR.md#17-the-machine-measures-its-own-tilt)).
  A joint's effort is the actuator force at its degree of freedom, in newtons or
  newton-metres; the telescope reports its tip section, which carries the head
  load in series through every section above the first that is still at home.
  The carrier pose — the bed's axis, its arc's mid direction, and its root
  radius — is returned in the world frame so the executor can bound the
  carrier's clearance to a pane surface. The backend resolves its own indexes
  from semantic ids and never returns them.
- **Rendering, optionally.** A run may render through MuJoCo's OpenGL renderer,
  through Filament, through the offline renderer behind the render contract, or
  not at all. The choice does not change a simulated result.

## The legacy backend is removed

MuJoCo is the only simulator. The legacy backend, its package, its scripts, its
dependency, and the extras split that installed it were deleted in one change;
no runnable path constructs a scene or steps physics through it any more. Its
recorded cost is history: 98.7 to 220.6 s to build one representative
residential scene, 0.74 to 0.84 times real time with the visualizer disabled,
and 7.5 to 7.9 GB peak memory. On the same laptop MuJoCo compiled the same
scenes in 4.4 to 7.4 ms and stepped at 4.5 to 15 times real time with the brush
in contact, in about 129 MB.

No mechanism or motion check was carried on the legacy backend: the robot is
proven on MuJoCo, because the placeholder proves nothing and there is nothing to
re-prove. A legacy result is a regression reference, never acceptance. The
removal does not close a capability: the mechanism re-proof, the first
motion-backed cleaning and navigation acceptance, the scene-loading step, and
the policy observation binding still wait on measured owner acceptance. The
steps that remain are in [the simulation todo](todo.md).

## Migration order

The order is capability work, because each step produces a working result rather
than scaffolding for the next.

1. **The package.** Add the locked dependency, the backend package with a URDF
   robot builder and a `ResidentialSceneSpec` scene builder, and one end-to-end
   test that starts the backend, resets, steps, and reads a measured value. The
   import rule that refuses a MuJoCo import outside this package already exists
   in `check_import_boundaries.py`. Nothing else moves until this exists.
2. **The robot mechanism.** The mechanism results, which Genesis never
   produced: the created geometry and motion review (`ROB-005`), wheel-driven
   travel (`ROB-003`, `MOB-017`), mast and outrigger articulation (`ROB-004`,
   `ARM-012`), passive mast compliance against the `0.1127 m` analytic reference
   (`ARM-013`), and the compliant brush (`ROB-006`). The brush measurement
   decides between a tuft array and a flex body.
3. **The motion-backed reruns.** Autonomous pane cleaning (`CLN-005`) and job
   site navigation (`MOB-008`) rerun on MuJoCo, with earlier results kept as
   history.
4. **The scene loading stage and the policy observation binding** rerun on
   MuJoCo, so a generated scene again produces measured policy observations end
   to end.
5. **The CI tier rules.** The test tiers, lifecycle budget, SDF resolution
   budgets, terrain proxy, and culling rules of the legacy tier are replaced by
   MuJoCo-tier rules. None of that machinery is ported without a measured need,
   because it existed to make a scene build that now takes milliseconds
   affordable.
6. **The legacy backend removal.** Done: the adapter, its tests, its dependency,
   and the scripts that only served it are deleted.
