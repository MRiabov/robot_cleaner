# Sensors

The inventory of everything the machine measures with, and everything it emits
to be measured with. It answers one question per device: what does this
measure, and which part of the machine spends the value.

This is one document and not two, because an emitter is not a subsystem of its
own. A pose marker exists only to be seen, so it belongs beside the camera that
sees it. The hardware folder also carries nine entries against a fan-out limit
of ten, so a separate document would spend the last one on a split the reader
would have to re-join.

The physical machine is in [architecture](architecture.md), the mast and head in
[mechanism](mechanism.md), the channel that measures the head's pose in
[brush pose](brush-pose.md), and the loads that decide how the machine may move
in [stability](stability.md).

## What the machine carries

| Device | Count | Measures | Spent by |
| --- | --- | --- | --- |
| Front camera | one | the ground ahead, the approach, an obstacle | navigation, supervised driving |
| Rear camera | one | the ground behind, the towed hose | reversing, hose and cable awareness |
| Elevated camera | one | the front elevation, and whatever it is pointed at | window detection, pane selection, remote view |
| Cleaning-head camera | one | the brush's contact face | tool pose, brush contact, pane edges |
| Chassis inertial unit | one | the vehicle's gravity direction and angular rate | tilt, mast calibration, the stability gate, the safety seam |
| Camera inertial unit | one | the measuring camera's gravity direction and angular rate | the camera's own direction, and the camera end of the relative pose |
| Head inertial unit | one | the head's gravity direction, angular rate, and acceleration | [brush pose](brush-pose.md) orientation, the wobble the preload is sized against, impact detection |
| Pose markers | four on the mast, three or four on the head | their own positions in an image | [brush pose](brush-pose.md) |
| Support load sensing | the legs and the wheels | the load each support carries | the stability gate |
| Actuator position feedback | yaw, elevation, extension, and the camera's pan and tilt | where each joint is | mast kinematics, and the measuring camera's direction |
| Actuator current sensing | mast and elevation | the effort an axis holds | limit and stall detection |
| End-of-travel detection | each end of each axis | a structure the axis has reached | drive protection |
| Water sensing | one | flow, and the reserve the tank holds | water conservation, the route |

No device on this list is a safety argument on its own. A stale value is
refused, never used, and the bound that a safety decision spends is the one the
owning document states.

## Cameras

Four cameras. What each one measures is here; where it is mounted and what that
costs is [architecture](architecture.md#cameras-and-sensing-hardware).

**Front.** Low and wide on the chassis. It serves supervised driving and the
approach, so it wants the ground and the obstacle, not the pane.

**Rear.** Rear or rear-side on the chassis. It serves reversing and the hose and
cable the machine tows, which is the thing a forward-facing set cannot see.

**Elevated.** On a retractable mast or slide above the chassis, and it turns to
look around. It serves front-elevation context, window detection, pane
selection, the remote view, and the second viewpoint a person asks for. It pans
about the vertical and tilts about the horizontal, inside the black semisphere
housing of the CAD draft
([ADR 24](ADR.md#24-the-elevated-camera-turns-to-look-around)).

It is also the measuring camera. While the mast operates it is held at a home
direction and the [brush pose](brush-pose.md) channel reads the markers from
there, so one camera covers looking around and measuring
([ADR 27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
The home direction is the preferred one, not an assumption: the camera inertial
unit and the pan and tilt feedback measure where the camera actually points on
every exposure, so a bounded deviation is a visibility cost rather than a lost
measurement
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
While the chassis moves there is no pose to measure and it points anywhere
inside the swept envelope
([ADR 26](ADR.md#26-the-elevated-cameras-pointing-follows-the-physical-mode)).

It is the only camera of the four that turns. The front, rear, and
cleaning-head cameras are fixed to the part that carries them.

**Cleaning-head.** Behind the cleaning head, on two rods fixed to the mast
([ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)).
It serves fine alignment, the brush contact, the pane edges, and the
cleaning-path input. Its name is the view it provides, not a mount on the head.

## Inertial

Three units, each answering a different instability: the vehicle's orientation,
the camera's orientation relative to the scene, and the mast's orientation
separately from the camera. They are not a redundant copy of one another. The
chassis unit is the vehicle reference, the camera unit makes the measuring
camera's direction a measured quantity, and the head unit makes the head's
orientation a measured quantity that is independent of the camera.

### The chassis inertial unit

A six-axis sensor, three-axis accelerometer and three-axis gyroscope, rigid to
the chassis. It reports the gravity direction in the chassis frame, fused to a
pitch and a roll within a `0.1 s` freshness bound
([ADR 17](ADR.md#17-the-machine-measures-its-own-tilt)). Three consumers read
it: the mast kinematics calibration, which needs the chassis rotation to turn a
target in the world frame into joint angles; the stability gate, whose gravity
vector would otherwise be assumed vertical; and the runtime safety seam, which
refuses mast operation on a missing, stale, or unsafe tilt.

The heading is not one of its outputs. A gravity sensor cannot see a rotation
about the vertical axis, because that rotation leaves the gravity direction
unchanged, so the heading comes from the base pose and the chassis rotation
supplies only pitch and roll.

### The camera inertial unit

Rigid to the measuring camera's housing, on the camera's short mast above the
chassis. It measures the camera's own orientation, so the projection into the
image is done from the direction the camera actually has rather than from the
direction it was calibrated at
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

It exists because the camera rides a mast and turns. The camera mast extends and
complies, and the pan and tilt move the housing; without a unit on the housing
the channel has to assume a fixed home direction, which is the assumption that
made a pointed camera a lost measurement. With the unit the camera's gravity-
referenced orientation is measured on every exposure, and the pan and tilt
feedback supplies the rest. The home view becomes the calibrated preferred
direction rather than a condition the channel depends on.

It is not a substitute for the chassis unit. The vehicle's tilt is the chassis
unit's output; the camera unit measures the camera, which is a different body
when the camera mast or its pointing moves.

### A head inertial unit

Carried, rigid to the mast tip beside the cleaning-head camera package, so its
mass enters the mast-tip mass the stability calculation already tracks and its
cable shares the camera harness.

It exists because nothing else sees the wobble at the rate the wobble happens,
and because the mast's orientation has to be known separately from the camera's.
An encoder sits upstream of the gearbox, the mast, and the head compliance, so
it reports the pose the machine asked for. The measuring camera is `30` to `70`
ms behind, and a `50 ms` delay keeps `45` degrees of phase margin only below
`2.5 Hz`, so a ring at `1 Hz` is inside its bound and a ring at `3 Hz` is
outside it. The inertial unit is the only channel whose bandwidth covers the
oscillation, and the optical channel bounds its drift in return
([ADR 23](ADR.md#23-the-mast-tip-carries-an-inertial-unit)). Together with the
camera unit it also gives the relative camera-to-head rotation the optical
translation solve consumes
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

It is not there to explain a compliant camera mount. A mount that springs under
load is a mounting defect, and sensing it costs a second unit and a fusion step
where a stiff mount costs a bracket. The mount is fixed to the mast for that
reason
([ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)).

## Pose markers

Four on the mast, one at each section exit, and three or four on the cleaning
head's bottom face. Each is a near-infrared emitter around `850 nm` with its own
modulation frequency, and its identity comes from that frequency rather than
from its size or its colour
([ADR 21](ADR.md#21-a-pose-marker-sits-at-each-section-exit),
[22](ADR.md#22-a-pose-marker-is-identified-by-its-modulation)). The head group
is coplanar because the orientation comes from the inertial units, not from the
markers' plane
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

There is no emitter on the camera. A lens cannot image its own housing, and the
mast markers already give the camera its reference; the camera end of the
relative pose is the camera inertial unit's
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
The arrangement and what each group measures are in [brush pose](brush-pose.md).

## Load and contact

**Support load.** Each outrigger foot and each wheel reports the load it
carries. The stability gate reads the deployed stance from it, and mast
operation is refused until both feet confirm support.

**Actuator position and effort.** Yaw, elevation, and extension carry position
feedback; the elevation axis also needs current or load sensing, because an
actuator request past its structural stop stalls the motor, and the current is
what protects the drive even though the stop bounds the pose
([mechanism](mechanism.md#elevation)).

**Brush contact.** No carried device measures it today. The candidates are a
contact switch, a load cell, a spring-deflection sensor, motor-current inference
from the mast and elevation load, and a camera watching the brush contact. None
of them observes the head's true pose on its own, and none separates the
bristles from the chain that carries them
([mechanism](mechanism.md#cleaning-head)).

Two bounds are in force, and they belong to different layers. The plan bounds
the press on the carrier's clearance
([cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)),
because a clearance is what a plan can hold. The mechanism bounds the load on
force
([runtime ADR 05](../runtime/ADR.md#05-the-mast-guardrail-bounds-the-press-and-keep-out-below-every-operator)):
`10 N` soft and `20 N` hard, provisional until the P2 measurement. Its intended
hardware channel is a contact sensor at the brush mount, which this machine does
not carry yet; until it does, the carrier gap and the measured effort are the
interim channels, and the report names which one it spent.

## Water

One flow, pressure, or low-flow measurement and a reserve estimate. The reserve
estimate is what lets the machine warn before it enters an
access-constrained area it cannot leave with the water it holds, and the flow
measurement is what lets a pass use a conservation profile where cleaning
quality allows ([architecture](architecture.md#water-system)).

Which instrument carries it is deferred to P2 by the owner on 2026-11-03. Until
then the reserve is computed from the commanded flow and the time the valve was
open, and the simulator carries no water sensor at all: P0 and P1 are simulator
suites, and no decision in either reads a water quantity. The instrument belongs
to the built machine, where the filter loads, the supply pressure varies, and a
computed reserve drifts away from the tank it describes.

## Candidates and upgrades

These are recorded so a later reader does not propose them as new. Each is held,
not carried, and each names what it would cost.

| Candidate | What it would add | What it costs |
| --- | --- | --- |
| A stereo pair on the measuring camera | depth observability, and no monocular ambiguity | a second camera, optics, baseline calibration, and synchronisation |
| A 360 degree camera for the elevated view | one sealed unit covering every direction, no mechanism to wear, and no need to hold it at home while it measures | unit price, off-axis distortion that is harder to calibrate, and dewarping at the frame rate the view needs; the same sensor spread over a whole sphere is about `1.2` times coarser and puts the markers in the lens's least accurate region |
| A global shutter | no rolling-shutter smear | justified only if a rolling shutter with short exposure cannot stay inside the error and diagnostic bounds |
| Fibre strain sensing along the mast | a direct curvature measurement | temperature compensation, shape estimation, telescoping-section routing, and cost |
| A magnetometer | a heading not tied to the base pose | near a house the field is bent by rebar, frames, gutters, and the robot's own current by more than the angle is worth |

## Freshness and authority

Every channel reports a value with a timestamp and a freshness bound, and the
runtime refuses a stale value instead of using it. The bounds belong to the
producer and are stated with the channel, not here: the tilt bound is `0.1 s`
([ADR 17](ADR.md#17-the-machine-measures-its-own-tilt)), and the pose channel's
contract is an open question in [brush pose](brush-pose.md#open-questions). A
channel whose bound has no value is not usable, and its absence is a refusal
with a reason rather than a zero.

## Open questions

- How does the elevated camera look around: the semisphere housing of the CAD
  draft, a pan and tilt assembly, or a 360 degree module? The answer changes
  [24](ADR.md#24-the-elevated-camera-turns-to-look-around), the simulated
  camera's degrees of freedom, and the unit cost of the camera set. The shell is
  intended to be load- and scratch-bearing, so the lens is protected from the
  pane, the spray, and the debris, and the cover is the replaceable part.
  A transparent shell is then a refractive element in the optical path and a
  mounting surface that scratches and fogs, so the cover's interval is decided
  with the mount. Deferred by the owner on 2026-11-03 as P2.
- Which water quantity is measured: flow, pressure, a low-flow switch, or the
  reserve estimate alone? The four answer different questions, and the reserve
  warning depends on which one is carried. *Deferred by the owner on 2026-11-03
  as P2:* no P0 or P1 decision reads a water quantity, and the computed reserve
  stands until the built machine needs the instrument.

## Resolved questions

- Does a head inertial unit earn its place at the mast tip? *Answered (owner,
  2026-11-03):* yes, rigid to the mast tip, because the wobble's rate is outside
  every other channel's bandwidth and the mass is negligible against the harness
  it shares ([23](ADR.md#23-the-mast-tip-carries-an-inertial-unit)).
- Is the measuring camera the elevated camera or a dedicated module? *Answered
  (owner, 2026-11-03):* the elevated camera, held at home while the mast
  operates, so no second camera is carried
  ([27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
- Who points the elevated camera? *Answered (owner, 2026-11-03):* any caller:
  the human operator, the remote supervisor, or a policy action added later. The
  physical mode decides what the pointing costs the measurement, not whether it
  is allowed, and the current policy owns no pointing action
  ([28](ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays)).
