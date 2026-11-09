# Brush pose

The optical channel that measures where the cleaning head actually is and how
far the mast has bent. [Mechanism](mechanism.md) states that it cannot be
derived from actuator feedback alone; this document is the arrangement that
measures it, the processing that makes the measurement usable, and the three
places the rest of the machine spends it.

It measures **position and shape**, not pose. The head's orientation comes from
the three inertial units, and the camera's own direction is measured on every
exposure
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
That split is what makes the channel precise enough to spend: the camera's
best-conditioned direction is the pane-normal position, and the brush tolerates
the `±5°` of orientation the inertial units leave.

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
| Carrier position | robot frame, measured | the gap the press holds depends on where the carrier is |
| Carrier orientation | robot frame, supplied by the head inertial unit and kinematics | the presentation angle sets the press depth, at `0.88 mm` per degree |
| Mast shape | robot frame, measured | the lateral displacement at each section exit, which integrates to the deflection |

The channel reports a measured position and a measured shape, and accepts the
orientation as an input; it never reports a contact. The camera does not solve
the orientation because the inertial units do it better and the brush tolerates
`±5°`
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
It cannot separate bristle deflection from mast bending, joint play, and head
compliance, because one optical measurement sees their sum
([cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
The bristle tips are not a marker, and no arrangement of markers makes them one.

The shape is still invertible. A section offset is the displacement of one of
the reduced beam's bending stations, so a consumer may solve the offsets for the
transverse load that produced them. That is a consumer of this channel carrying
this channel's error bound; it is not this channel reporting a contact, and the
measurement stays a position and a shape.

## What the build carries

The channel is built as the ideal chain below: the simulator places the markers,
projects them through a calibrated `60` degree lens aimed along the camera's
measured direction, and the estimator recovers the shape from the section-exit
planes and the head position by a translation solve, with the orientation
supplied by the inertial units. The detection is ideal in that the camera does
not vibrate and every marker is found; the centroid is not ideal. The derivation
carries `0.1`, `0.3`, and `1.0 px`, and the current 1 MP/60 degree lens puts a
`2.3 px` spot at `3 m` and `1.0 px` at `6.5 m`. The conservative design case is
`1.0 px`; `0.1 px` is a stretch a higher-resolution or deliberately defocused
spot has to earn. It refuses by name - a missing marker, a modulation
that does not match, a stale capture, an over-bound deflection, a degenerate
solve - and the cleaning executor refuses the waypoint when a required channel
is not available.

The camera's home direction is calibrated once, at the nominal middle of the
working elevation band and the telescope's travel. It is the preferred view, not
a condition the channel depends on: the camera inertial unit and the pan and
tilt feedback measure the direction actually used on each exposure, so a
pointing deviation is a visibility and update cost rather than a lost
measurement
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
The simulated housing is pinned to the home direction, so the measured-direction
path waits for the pointing mount the [hardware todo](todo.md) carries.

The simulated chain samples at the contract's `30 Hz` and stamps the exposure
`50 ms` before the read, so the consumer sees a held estimate between exposures
rather than a value refreshed at the control tick.

`In code:` `BrushPoseEstimator`, `IdealBrushPoseSensor`, `BrushPoseReader`,
`policy/features/cleaning/brush_pose/`,
`simulation/infrastructure/bindings/brush_pose_binding.py`,
`simulation/mujoco/brush_pose.py`.

## Emission and reception

The channel is one camera and two marker groups. Both groups are watched by the
same camera in the same image, so the mast's shape and the head's position share
one timestamp and one calibration. The orientation is not in this image; it is
the head inertial unit's.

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
elevation band. The build calibrates a home direction from the camera to the
middle of that working elevation band as the preferred view, and the mount that
lets the housing
reach it is the P2 action in [the hardware todo](todo.md). The home direction is
not an assumption the measurement depends on: the camera inertial unit measures
the housing's gravity-referenced orientation and the pan and tilt feedback
measures the rest, so the direction used is the direction the exposure actually
had
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

Measured is not the same as trusted. The camera's direction is read on each
axis at the output rather than the motor, and the inertial unit supplies the
orientation the axes cannot, so a return that lands off home is a measured angle
instead of an unknown one. The mount is locked while an exposure runs, because a
camera that moves during it blurs the marker and dates it wrongly.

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
gross shape and for the stall, not for a station-by-station comparison. It is
also not enough for a load read from the shape: an unconstrained station hides a
load component the inverse cannot see, so that use makes the second marker a
requirement rather than a redundancy.

### The constellation on the cleaning head

Three non-collinear markers determine a translation once the rotation is known;
a fourth gives redundancy and tolerates one failed marker. The group is four
coplanar emitters on the head's bottom face, spread across the brush, where the
base camera sees the plane nearly fronto-parallel. It does not resolve a pose
and does not need to: the head inertial unit supplies the orientation, so the
markers' plane may be coplanar without losing the depth to the planar degeneracy
([ADR 29](ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

The rear face is the wrong group for this channel, though not because its
translation is unusable. The camera looks up the mast, so the rear-face plane is
edge-on (`85.8°` incidence) and its four centroids span `44.8 px`; the
translation gap survives at `5.86` and `13.24 mm` at `3.0` and `6.5 m` under the
conservative `1.0 px`, but it is three times worse conditioned than the bottom
group, its along-pane error is three times larger, and the group sits behind the
brush. The bottom face is seen at `5.0°` and spans `135.8 px`, and its
translation gap is `2.09` and `4.82 mm`
([the derivation](../../scripts/numeric-derivation/hardware/brush_pose/derive.py)).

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

The chain is assumed ideal in one respect only: the camera does not vibrate and
every marker is found in every frame, with no reflection producing a false one.
The centroid is **not** ideal. Its noise is a real property of the detector, the
exposure, and the spot's sampling. The derivation carries `0.1`, `0.3`, and
`1.0 px`; the conservative design case is `1.0 px`, because the current lens
puts a `1 px` spot on the sensor at full reach. The earlier exact-centroid
results were a property of the synthetic data, not of the channel, and the
numbers in [what the channel must hold](#what-the-channel-must-hold) are stated
under the `1.0 px` case with the sub-pixel case beside it. The safety numbers
are re-verified at P2 rather than argued here.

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

Three sources feed it. The marker chain reports the shape and the head position;
the camera and head inertial units report the two orientations, and their
relative rotation is an input to the optical solve; joint feedback reports what
the actuators were told. The optical channels are compared with the kinematics
and with the inertial units, and a disagreement outside the validated envelope
raises a named fault instead of being averaged away
([channel state](../glossary.md#channel-state)).

Because the rotation is known, the optical solve is a **translation**, not a
pose. Each centroid is a bearing, each marker a known offset in the head frame,
and the marker equations are linear in the head origin. The gap is therefore the
image-plane direction: one pixel is `3.1` to `6.8 mm` at `3.0` and `6.5 m`, and
the four-marker fused solve is `1.91` to `4.53 mm` at the conservative `1.0 px`.
The depth along the line of sight is the weak direction and is the along-pane
component, not the press. The exact-centroid planar solve is retired: it
recovered a rotation the inertial units already have, and its weak scale mode
turned a fraction of a pixel into degrees.

Denoising has two separate jobs and they are not the same filter. Averaging over
markers removes random detection noise and is what the redundancy buys. It does
nothing for spray on the lens, a reflection that mimics a marker, or motion
blur, and those are rejected by the exposure, the modulation, and the channel
state rather than by averaging.

The two groups are not independent outputs of one solve. The four section
bearings constrain the shape, the rigid chain carries that shape to the head,
and the four head bearings observe the head directly. The estimate fuses both,
so the mast markers are a second measurement of the head as well as the shape
measurement: eight bearings against the translation and the elastic coordinates
together. The average is within one exposure, not a temporal filter, and it is
why the redundancy is worth carrying past the three markers a pose needs.

The shape is fit as a stepped cantilever with two load parameters, a tip load
and a uniform load, which the four station samples over-determine. The fit
predicts the tip gap and is fused with the head group's direct gap. At the
conservative `1.0 px` the shape fit gives `4.78` and `13.23 mm` at `3.0` and
`6.5 m`, the head group `2.09` and `4.82 mm`, and the fused bound `1.91` and
`4.53 mm`; at the `0.1 px` stretch the fused bound is `0.19` and `0.45 mm`. That
is a real but modest reduction, because the head group is already the stronger
measurement in the gap direction; the larger benefits are availability and
shape, since the fit predicts the head when a head marker is occluded and
reports the shape the beam integrates. The fit's covariance is the sensor term
only: the mechanism description's load distribution and the motors' real noise
are outside it
and dominate on a built machine.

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

The channel reports a measured head position and shape in a documented robot
frame with a timestamp, an age, the source set, a calibration revision, and a
conservative error bound. The orientation it carries is the inertial unit's
input, named as such in the source set, not a camera measurement. Its
[channel state](../glossary.md#channel-state) is at least valid, degraded, or
unknown: the controller always knows whether the estimate is usable, and a
stale value never stays authoritative.

A missing or stale camera orientation, whether from the inertial unit or from
the pan and tilt feedback, is one of the conditions that make the channel state
unknown. A **measured** direction that is not home is usable: the projection is
done from the direction the exposure had, so the home view is a preference, not
a condition. In the code the channel reports the policy observation's
`ChannelState`, so `AVAILABLE` is the usable channel state and `STALE`,
`MISSING`, and `FAILED` are the named ways it is not; the estimate's error bound
is what separates a usable measurement from one that is over-bound. A permitted
deviation costs visibility and update time while the markers remain in the
field, which is the cost
[ADR 28](ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays) puts a
bound on, not a lost measurement.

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
| Gap error | `0.005 m` | the contact bound | the fused solve is `1.91` to `4.53 mm` at `3.0` to `6.5 m` under `1.0 px`, plus `1.86 mm` of rotation bias at `0.5°`; the `0.1 px` stretch is `0.19` to `0.45 mm` |
| Along-pane error | `0.010 m` sigma at `0.1 px`, `0.104 m` at `1.0 px` | the swath, not the press | the depth along the line of sight, the solve's weak direction, at `6.5 m` |
| Update rate | `30 Hz` | the control loop | well above the `2.5 Hz` crossover a `50 ms` camera closes |
| Latency | `70 ms` | the control loop | the slow end of the camera's `30` to `70 ms` path |
| Measurement age | `0.1 s` | the freshness refusal | the bound the tilt channel already uses |
| Stopping distance | `0.020 m` | the approach speed | latency times speed |
| Fault-detection time | `0.1 s` | the refusal | a safety figure |

The orientation is **not** a camera bound. The head inertial unit supplies it,
and the brush's own `±5°` tolerance (`maximum_tilt_rad`) is the number the press
spends. The translation solve needs the relative camera-to-head rotation better
than about `0.5°`, which is well inside the inertial units' accuracy; a rotation
error of that size moves a `0.21 m` marker offset by about `1.9 mm`.

The last two rows are motion and safety numbers rather than sensing numbers: the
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
| `3.1` to `6.8 mm/px` | lateral resolution of one pixel at `3.0` and `6.5 m` |
| `2.26` and `0.98 px` | the emitter's image diameter at `3.0` and `6.5 m`, from the 7 mm lens and 866 px focal |
| `1.0 px` | the conservative centroid noise the contract is stated at; `0.1 px` is the stretch |
| `0.5°` | the relative-orientation accuracy the translation solve needs; a `0.21 m` offset moves `1.86 mm` at that angle |
| `±5°` | the brush's tilt tolerance, already `maximum_tilt_rad` |
| `2.09` and `4.82 mm` | the direct head-group gap sigma at `3.0` and `6.5 m` under `1.0 px` |
| `4.78` and `13.23 mm` | the four-station cantilever fit's gap sigma at the same ranges |
| `1.91` and `4.53 mm` | the fused gap sigma from both groups |
| `19.44` and `103.78 mm` | the four-marker along-pane sigma under `1.0 px` |
| `0.19` and `0.45 mm` | the fused gap sigma under the `0.1 px` stretch |
| `1.94` and `10.38 mm` | the along-pane sigma under the `0.1 px` stretch |
| `5.0°` and `135.8 px` | the bottom group's incidence and image spread |
| `85.8°` and `44.8 px` | the rear group's incidence and image spread |

Every row is arithmetic over a recorded reference or a stated constant. The
marker geometry and translation rows come from
[the marker-geometry derivation](../../scripts/numeric-derivation/hardware/brush_pose/marker_geometry.py),
and the rest from
[the brush-pose derivation](../../scripts/numeric-derivation/hardware/brush_pose/derive.py),
which writes
[`results.json`](../../scripts/numeric-derivation/hardware/brush_pose/results.json).
The stiffness and the wind row rest on the stepped-beam reference, not on a
built mast; the damping row is a material-typical figure the bench replaces.

## Open questions

- Do the channel's numbers still hold? The table above is the build's contract,
  and the two safety numbers in it are re-verified at P2 rather than settled
  here ([hardware todo](todo.md)).
- One marker per section or two? One closes the shape and the stall; two close
  the station-by-station comparison against the reduced beam. A load read from
  the shape needs all five stations, so that use makes two the requirement. The
  answer changes [ADR 21](ADR.md#21-a-pose-marker-sits-at-each-section-exit) and
  what the measurement may claim about the reduced beam.
- What is the along-pane bound, and how wide must the head group be to meet it?
  The gap is the press; the along-pane term is the swath, and its bound follows
  from the marker spread and the range rather than from the contact window. The
  head group is four coplanar pods across the brush; a wider spread improves the
  depth at the cost of a bracket the head does not have yet.
- Does the cleaning-head camera remain the tool-pose channel for the near-field
  contact, with this channel adding the shape, or does the measured-direction
  camera replace it? The answer changes the tool-pose row in
  [cleaning ADR 06](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  and the cleaning-head camera's mount.

## Resolved questions

- Is the measuring camera the elevated camera the machine already carries, or a
  dedicated module? *Answered (owner, 2026-11-03):* a dedicated module, because
  the elevated camera turns to look around and a camera that turns carries its
  calibration with it. Overturned the same day: there is no second camera, and
  the elevated camera measures while it is held at home
  ([27](ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
