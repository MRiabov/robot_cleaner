# Brush pose

The optical channel that measures where the cleaning head actually is and how
far the mast has bent. [Mechanism](mechanism.md) states that it cannot be
derived from actuator feedback alone; this document is the arrangement that
measures it, the processing that makes the measurement usable, and the three
places the rest of the machine spends it.

The physical machine is in [architecture](architecture.md), the loads that bend
the mast are in [stability](stability.md), and the choices behind this channel
are in [the decisions](ADR.md).

## What is unobservable today

Joint feedback reconstructs a commanded pose from yaw, elevation, and extension.
The achieved pose differs from it by the
[mast deflection](../glossary.md#mast-deflection): the displacement of the head
from the pose the rigid kinematic description predicts. The glossary is precise
about the direction and it matters here — the deflection is not a downward drop,
and the part that changes the contact gap is its component along the pane
normal.

That component is larger than the budget that has to absorb it. The recorded
reference is `0.1127 m` of tip deflection at `6.5 m` reach under a `5 N`
transverse load, against an `18 mm` operating window below first contact
([cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
The deflection is `6.3` times the whole window at that load
([the derivation](../../scripts/numeric-derivation/hardware/brush_pose/derive.py)).

That makes the contact gap the tighter wind limit. A `10 m/s` wind on the full
mast bends it by about `0.236 m`, and the deflection spends the whole window at
`2.76 m/s`, before any of the window is given to the pane surface estimate.
[Hardware ADR 10](ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)
sets a `6 m/s` mean working wind on stability grounds, so the two bounds do not
meet: stability permits a wind the contact gap cannot spend.

The head's angle is the second term and it is much smaller: at the `0.005 m`
design compression the gap falls by `0.88 mm` per degree of head angle at `45`
degrees. That ordering is the design rule for this document. Position and shape
are worth measuring first; the angle is worth measuring second; the bristles'
compression is not measurable at all and is not attempted.

## What the channel measures

| Quantity | Frame | Why it is spent |
| --- | --- | --- |
| Carrier position | robot frame | the gap the press holds depends on where the carrier is |
| Carrier orientation | robot frame | the presentation angle sets the press depth, at `0.88 mm` per degree |
| Mast shape | robot frame | the lateral displacement at each section exit, which integrates to the deflection |

The channel reports a pose and a shape, and never a contact. It cannot separate
bristle deflection from mast bending, joint play, and head compliance, because
one optical measurement sees their sum
([cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
The bristle tips are not a marker, and no arrangement of markers makes them one.

## What the build carries

The channel is built as the ideal chain below: the simulator places the markers,
projects them through a calibrated `60` degree home view, and the estimator
recovers the shape from the section-exit planes and the pose from the
constellation's planar arrangement. It refuses by name - a missing marker, a
modulation that does not match, a stale capture, an over-bound deflection, a
degenerate solve - and the cleaning executor refuses the waypoint when a
required channel is not available.

The camera's home direction is calibrated once, at the nominal middle of the
working elevation band and the telescope's travel, and held. The simulated
housing is pinned to one direction, which is the mount action the
[hardware todo](todo.md) still carries, so a bounded pointing deviation is
modelled in
[ADR 28](ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays) and not
exercised here.

The simulated chain samples at the contract's `30 Hz` and stamps the exposure
`50 ms` before the read, so the consumer sees a held estimate between exposures
rather than a value refreshed at the control tick.

`In code:` `BrushPoseEstimator`, `IdealBrushPoseSensor`, `BrushPoseReader`,
`policy/features/cleaning/brush_pose/`,
`simulation/infrastructure/bindings/brush_pose_binding.py`,
`simulation/mujoco/brush_pose.py`.

## Emission and reception

The channel is one camera and two marker groups. Both groups are watched by the
same camera in the same image, so the mast's shape and the head's pose share one
timestamp and one calibration.

### The camera

The measuring camera is the [elevated camera](sensors.md#cameras) on its own
short mast above the chassis. There is no second camera
([ADR 27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
The placement is the whole point: a camera on the cleaning mast rides the bend
it is meant to measure, so it can report the head relative to the mast tip and
nothing about the mast below it. A camera on the chassis side sees the entire
chain and is the only viewpoint from which the deflection is observable
([ADR 20](ADR.md#20-the-pose-camera-watches-the-mast-from-the-base)).

The camera has no clean position either. The mast stands in the middle of the
view at short range, and the view has to cover the `30` to `80` degree working
elevation band. That is why it is held at home and calibrated there rather than
tracking: a direction that changes is a transform that changes with it. The
build calibrates the home direction from the camera to the middle of the
working elevation band
and holds it for the run; the mount that lets the housing reach that direction
is the P2 action in [the hardware todo](todo.md).

Held is not the same as trusted. The camera's direction is read from absolute
feedback on each axis, at the output rather than the motor, so a return that
lands off home is a measured angle instead of an unknown one. The mount is
locked while an exposure runs, because a camera that moves during it blurs the
marker and dates it wrongly.

### The marker chain on the mast

One marker sits at the exit of each telescopic section, just below the rim
rather than on it, because the rim is the guide and wear region and the place
water runs down and dries. A marker at a section exit is at one of the reduced
beam's four upper bending stations
([simulation hardware-definition ADR 03](../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)),
so the measurement basis and the mechanism description name the same stations,
with no interpolation between them.

The chain is sparse on purpose and it fails in a known direction. Sequential
extension ([hardware ADR 11](ADR.md#11-the-mast-extends-sequentially)) means a
section's marker emerges when that section is driven, and when the mast is
contracted the section tops stack and the markers coincide. That degeneration
lands where the error is smallest: tip deflection grows with the cube of reach,
and the section overlap bound is `0.30` to `0.40` degrees stacked against `2.15`
degrees at full extension. The channel is least useful where the machine needs
it least.

One marker per section is under-determined against the reduced beam. The beam
carries five stations on two orthogonal axes, so one axis has five elastic
degrees of freedom; four markers give four lateral constraints and leave one
degree unconstrained. A second marker on each section gives eight constraints
against five and three of redundancy. One marker per section is enough for the
gross shape and for the stall, not for a station-by-station comparison.

### The constellation on the cleaning head

Three non-collinear markers are the minimum that resolves a pose; two leave the
rotation and the depth ambiguous. A fourth marker resolves the coplanar
ambiguity that three points share and tolerates one failed marker. The
constellation is on the head's rear or top face, where the head camera does not
look and the spray does not land.

### Identity

A marker is identified by the modulation it emits, never by its size or its
colour. Tube diameters differ by a few millimetres, which is sub-pixel at the
far end of the mast, and a monochrome sensor discards colour. Distinct blink
frequencies let one camera separate every marker in one image, and they keep
identity through a partial occlusion that a fixed order would lose.

Short exposure with a band-pass filter is what makes the modulation readable in
daylight. The emitters are near-infrared around `850 nm`, the lens filters to
that range, and the exposure is short enough that the sun is background rather
than signal.

### Mounting and cabling

The marker adds grams and the wire is the cost. A marker chain needs a cable
through every sliding overlap, which is the same routing problem as the
cleaning-head camera cable and shares its answer. The cleaning-head camera's
mount already moved off the head and onto the mast for exactly this reason
([hardware ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)),
and the marker chain follows the same rule: put the fixed hardware on the mast,
not on the part that is meant to change.

The cost hypothesis is about `$5` to `$10` for the optical electronics at
production volume, reusing the existing compute, power, camera integration, and
head wiring. It excludes the enclosure, cable, connector, calibration,
assembly, incoming inspection, end-of-line test, maintenance, and conformity
work, and no supplier quote supports it.

## Estimation and denoising

### What the chain assumes

The detection chain is assumed ideal in the simulator and in the estimator:
every marker is found in every frame, its centroid is unbiased, and no
reflection produces a false marker. That is the assumption the numbers in
[what the channel must hold](#what-the-channel-must-hold) are stated under, and
it is why the safety numbers are re-verified at P2 rather than argued here.

A departure is handled by refusal, not by a fudge factor. A missed detection, a
blurred marker, or a reflection that survives the modulation check makes the
channel state unknown or degraded, and the consumer falls back to the assumed
deflection term rather than spending a bound the chain did not meet.

### Detection

Detection is a threshold on the demodulated signal, not on brightness. Each
exposure is short enough that only a marker emitting at its own frequency
produces a response, so a bright pane reflection and a sunlit wall are rejected
before any geometry runs.

### The estimate

The estimated quantities are the joint coordinates and the elastic coordinates
together. The prediction between images is the reduced beam the simulator
already carries, so the elastic coordinates are integrated dynamics rather than
free parameters, and the estimator can predict the shape instead of waiting for
one.

Two measurements feed it. The marker chain reports the shape; the constellation
reports the pose; joint feedback reports what the actuators were told. The
optical channels are compared with the kinematics and with the inertial unit,
and a disagreement outside the validated envelope raises a named fault instead
of being averaged away ([channel state](../glossary.md#channel-state)).

Denoising has two separate jobs and they are not the same filter. Averaging over
markers removes random detection noise and is what the redundancy buys. It does
nothing for spray on the lens, a reflection that mimics a marker, or motion
blur, and those are rejected by the exposure, the modulation, and the channel
state rather than by averaging.

### Latency

A rolling-shutter camera at `30` frames per second costs `30` to `70` ms end to
end: exposure, readout, transfer, and detection. The sample is timestamped at
mid-exposure, because stamping it on arrival adds the transfer and the
processing to the age of every value.

The delay sets the loop the camera may close. Keeping `45` degrees of phase
margin puts the crossover at `2.5 Hz` for a `50 ms` delay, so a wobble at `1 Hz`
is inside the bound and a wobble at `3 Hz` is not. At the deflection's amplitude
the head moves `35 mm` in one sample, which is nearly twice the operating
window, so the camera cannot be the signal that stops the press. It corrects the
slow drift; the head inertial unit and the geometry carry the fast response.

### The channel state

The channel reports head position, and orientation where observable, in a
documented robot frame with a timestamp, an age, the source set, a calibration
revision, and a conservative error bound. Its
[channel state](../glossary.md#channel-state) is at least valid, degraded, or
unknown: the controller always knows whether the estimate is usable, and a
stale value never stays authoritative.

An unverified or non-home pointing direction is one of the conditions that make
the channel state unknown, not a small calibration error. The channel is
measured from a camera that can be elsewhere, so the camera's own direction is
part of the measurement and is refused with it
([ADR 27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
In the code the channel reports the policy observation's `ChannelState`, so
`AVAILABLE` is the usable channel state and `STALE`, `MISSING`, and `FAILED`
are the
named ways it is not; the estimate's error bound is what separates a usable
measurement from one that is over-bound.
A permitted deviation spends the channel for the length of its pointing window
and the return after it, which is the cost
[ADR 28](ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays) puts a
bound on.

Missing, stale, non-finite, geometrically impossible, under-constrained, or
over-bound measurements cannot authorize continued hazardous motion. Losing the
channel turns the water off and stops or holds mast motion; automatic retraction
needs its own validated trajectory and enough surviving measurement. The channel
is never the only protection against excessive glass or frame force,
over-extension, instability, collision, or uncontrolled motion, and marker
identity survives partial visibility so a swap or a failed marker is detected
rather than believed.

The limits that decide it come from a hazard analysis before any data is
collected: required position and orientation error, update rate, latency,
measurement age, stopping distance, and fault-detection time. Those numbers are
preregistered, and they are not relaxed after failures are seen.

## What the consumer does with it

### The contact bound

The cleaning decision's `18 mm` window is spent on the pane surface and the mast
deflection together. When this channel is available the deflection term is
measured and the window is the sum of what remains; when it is unavailable the
assumed term stands and the bound is today's. The fallback is what keeps the
change from making an unavailable channel more dangerous than no channel.

### The stalled axis

`ARM-014` requires that an axis an obstruction holds stops being driven further,
with pressing force inside a declared bound. Motor current is the obvious
witness and a poor one: friction, hose drag, temperature, and the gravity moment
all move it, and none of them is an obstruction. The channel answers the same
question directly — an extension actuator command with no measured tip motion is
a stall — and it answers it independently of the current reading.

### The wobble the preload is sized against

The preload sits above the head's measured wobble and below the carrier bound
([cleaning ADR 13](../policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)),
and that decision already requires the wobble amplitude and the restitution to
be measured for the machine. This channel is that measurement. It is also where
the simulation's damping assumption is replaced: the simulator settles a `1 Hz`
wobble in `0.7 s` at its `0.70` damping ratio, while a carbon tube at
`0.02` takes `23.8 s`, and the bench decides which is true
([the derivation](../../scripts/numeric-derivation/hardware/brush_pose/derive.py)).

## What the channel must hold

The numbers the channel is built to, under the
[ideal detection chain](#what-the-chain-assumes), and who spends each one. A
bound with no spender is a wish rather than a requirement.

| Bound | Value | Spent by | Where it comes from |
| --- | --- | --- | --- |
| Position error | `0.005 m` | the contact bound | about seven centroid widths at `6.5 m` |
| Orientation error | `1` degree | the contact bound | a working number, not derived |
| Update rate | `30 Hz` | the control loop | well above the `2.5 Hz` crossover a `50 ms` camera closes |
| Latency | `70 ms` | the control loop | the slow end of the camera's `30` to `70 ms` path |
| Measurement age | `0.1 s` | the freshness refusal | the bound the tilt channel already uses |
| Stopping distance | `0.020 m` | the approach speed | latency times speed |
| Fault-detection time | `0.1 s` | the refusal | a safety figure |

The last two are motion and safety numbers rather than sensing numbers: the
stopping distance is what the approach speed may spend, and the detection time
is how long a dead channel may be believed. Both are re-derived at P2 with the
contact loop ([hardware todo](todo.md)), and the rest are the build's contract.

## Numbers and their derivations

| Value | What it is |
| --- | --- |
| `0.1127 m` | recorded tip deflection reference at `6.5 m` under `5 N` |
| `4061 N·m²` | effective bending stiffness the reference implies |
| `6.3` | deflection over the `18 mm` operating window |
| `10.5 N` | tip-equivalent load of a `10 m/s` wind at full reach |
| `0.236 m` | transverse deflection at `10 m/s` |
| `2.76 m/s` | wind speed at which the deflection spends the whole window |
| `0.62` to `1.22 mm/deg` | gap sensitivity to head angle, `30` to `80` degrees |
| `2.5 Hz` | highest crossover a `50 ms` camera may close |
| `35 mm` | head motion in one `50 ms` sample at the reference deflection |
| `4` and `8` | markers from one and from two per section, against five elastic degrees per axis |
| `0.31` to `0.68 mm` | lateral resolution of one centroid at `3.0` and `6.5 m` |

Every row is arithmetic over a recorded reference or a stated constant, and the
script that produces it is
[the brush-pose derivation](../../scripts/numeric-derivation/hardware/brush_pose/derive.py).
The stiffness and the wind row rest on the stepped-beam reference, not on a
built mast; the damping row is a material-typical figure the bench replaces.

## Open questions

- Do the channel's numbers still hold? The table above is the build's contract,
  and the two safety numbers in it are re-verified at P2 rather than settled
  here ([hardware todo](todo.md)).
- One marker per section or two? One closes the shape and the stall; two close
  the station-by-station comparison against the reduced beam. The answer changes
  [ADR 21](ADR.md#21-a-pose-marker-sits-at-each-section-exit) and what the
  measurement may claim about the reduced beam.
- Does the cleaning-head camera remain the tool-pose channel for the near-field
  contact, with this channel adding the shape, or does the held camera replace
  it? The answer changes the tool-pose row in
  [cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  and the cleaning-head camera's mount.

## Resolved questions

- Is the measuring camera the elevated camera the machine already carries, or a
  dedicated module? *Answered (owner, 2026-11-03):* a dedicated module, because
  the elevated camera turns to look around and a camera that turns carries its
  calibration with it. Overturned the same day: there is no second camera, and
  the elevated camera measures while it is held at home
  ([27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
