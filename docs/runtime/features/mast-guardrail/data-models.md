# Mast guardrail data models

## Models

### `MastKeepOutVolume`

One conservative convex volume in the world frame that the mast may not enter.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `scene_object_id` | string, non-empty | — | the scene object the volume stands for |
| `surface` | `MastGuardSurface` | — | the class that decides the clearance and the report |
| `center_m` | `(float, float, float)` | m | the volume's centre in the world frame |
| `orientation_wxyz` | `(float, float, float, float)` | — | the volume's rotation in the world frame |
| `half_extents_m` | `(float, float, float)` | m | the half extents along the volume's own axes |
| `clearance_m` | float, `>= 0` | m | the clearance this class keeps from the volume face |
| `tips_exempt` | bool | — | whether the bristle tips may enter this volume |

The volume is an **oriented** box, not an axis-aligned one. A scene box that is
rotated in the job-site frame (`BoxGeometry.roll_deg`, `pitch_deg`, `yaw_deg`)
inflates its axis-aligned bounds by up to half its diagonal, which is larger
than the `0.010 m` window-return clearance; an axis-aligned volume would either
be unenforceable or exclude a non-cardinal front elevation. A mesh or a height
map is conservatively boxed along its own axes. The broad phase uses the
inflated axis-aligned bounds; the narrow phase uses the oriented box.

### `MastKeepOutSet`

The precomputed set the guard reads each tick.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `volumes` | tuple of `MastKeepOutVolume` | — | every scene object with collision geometry |
| `target_pane_id` | string or absent | — | the pane whose glass the tips may touch |
| `target_frame_ids` | tuple of string | — | the frame regions whose members the tips may touch |
| `source` | `SCENE` or `ESTIMATED_MAP` | — | where the set came from |
| `observed_at_s` | float, `>= 0` | s | simulation time the set was taken at |

The set is rebuilt when the target window changes, not on every tick. An empty
`volumes` is `UNKNOWN`, never "clear": the guard holds every axis and reports
`CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN`. An empty allow-list means the
tips may touch nothing; that is `NO_TARGET` and does not stop motion.

### `MastPressObservation`

The measured contact load.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `force_n` | float, `>= 0` | N | the total contact force |
| `deepest_compression_m` | float or absent, `>= 0` | m | the deepest engaged tuft, when the channel measures it |
| `contact_normal` | `(float, float, float)` | — | the unit vector from the brush into the contacted face; a step with a positive component along it increases the load |
| `channel` | `MastPressChannel` | — | which measurement produced it |
| `no_pressure_effort_n` | float or absent, `>= 0` | N | the effort the mast would need at this pose with no cleaning pressure; absent for the force and gap channels, used only by `EFFORT_RESIDUAL` |
| `observed_at_s` | float, `>= 0` | s | simulation time of the measurement |
| `valid` | bool | — | whether the channel is present, current, and usable |

A load channel is a force, not a contact identity. Which scene object was
touched is the adapter's measured contact map, not this data model
([ADR 09](ADR.md#09-a-measured-non-target-contact-is-the-adapters-witness)). A
`contact_normal` from an invalid channel is not used: an invalid guard input
holds the axes into the target pane's face and allows the away step.

### `HeadBoxPose`

The rigid head's box in the world frame.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `center_m` | `(float, float, float)` | m | the box centre |
| `orientation_wxyz` | `(float, float, float, float)` | — | the box rotation |
| `half_extents_m` | `(float, float, float)` | m | the half extents of the rigid head |

### `TipEnvelopePose`

The full bristle bed's collision envelope in the world frame.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `center_m` | `(float, float, float)` | m | the envelope centre |
| `orientation_wxyz` | `(float, float, float, float)` | — | the envelope rotation |
| `half_extents_m` | `(float, float, float)` | m | the half extents of the bed envelope |

The envelope is the tip radius's arc over the carrier angle, plus the end-face
tufts, from the brush parameters; it is not the rigid carrier. A tuft that only
just touches a scene object is a contact.

### `MastBoomSegment`

One boom capsule in the world frame.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `lower_m` | `(float, float, float)` | m | the capsule's lower centre |
| `upper_m` | `(float, float, float)` | m | the capsule's upper centre |
| `radius_m` | float, `> 0` | m | the capsule radius |

### `MastGuardObservation`

One tick of measured values and one proposed step.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `measured_pose` | `(float, float, float)` | rad, rad, m | yaw, elevation, extension the joints report |
| `requested_applied_pose` | `(float, float, float)` | rad, rad, m | the pose the adapter proposed for this tick, before the guard |
| `head_pose` | `HeadBoxPose` | — | the head at the measured pose |
| `tip_envelope` | `TipEnvelopePose` | — | the bed at the measured pose |
| `boom_sweep` | tuple of `MastBoomSegment` | — | the boom at the measured pose |
| `axis_head_step_m` | tuple of three `(float, float, float)` | m | the head displacement each axis contributes to the proposed step |
| `axis_head_pose` | tuple of three `HeadBoxPose` | — | the head after that axis alone moves from the measured pose |
| `axis_tip_envelope` | tuple of three `TipEnvelopePose` | — | the bed after that axis alone moves |
| `axis_boom_sweep` | tuple of three tuples of `MastBoomSegment` | — | the boom after that axis alone moves |
| `keep_out` | `MastKeepOutSet` | — | the set the step must respect |
| `press` | `MastPressObservation` or absent | — | the measured load |
| `contact_event` | `MastContactEvent` or absent | — | the first-contact depth probe, when one was taken |
| `now_s` | float, `>= 0` | s | simulation time of this evaluation |

The per-axis bodies let the guard test an axis subset without importing
kinematics. The guard tests the convex hull of the measured body and the
selected axes' bodies. That hull contains the step that moves one axis at a
time exactly, and the simultaneous step to within its second-order term: at the
`6.5 m` reach and a `10 ms` tick the residual is tens of micrometres, which the
declared clearances absorb.

### `MastContactEvent`

A first-contact transient from the head inertial unit, used as a depth probe.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `observed_at_s` | float, `>= 0` | s | simulation time of the event |
| `measured_pose` | `(float, float, float)` | rad, rad, m | the joint pose at the event |
| `head_acceleration_mps2` | float, `>= 0` | m/s² | the transient magnitude that crossed the detection threshold |
| `approach_speed_mps` | float, `>= 0` | m/s | the measured tip speed at the event |
| `pane_depth_m` | float or absent | m | the pane-surface depth along the approach normal, derived from the pose and the known approach |
| `confidence` | float, `>= 0, <= 1` | — | how far the event is from the detection threshold |
| `source` | `HEAD_IMU` | — | the channel that saw it |

The event does not identify the face. The first contact is assumed to be the
target pane only when the approach is clear and the ground is known; a
contact with any other face is a property contact. The event seeds the
pane-surface depth for the press plan. It is not a force measurement and not a
safety argument.

### `MastGuardLatch`

The guard's only memory, carried between ticks.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `soft_press_engaged` | bool | — | whether the soft press bound is engaged and has not yet been released |

`reset()` clears it when the work area is installed and after a fault. The
keep-out has no latch: its test is fixed geometry, and a deadband there
would spend the clearance the keep-out exists to keep.

### `MastGuardDecision`

The guard's answer for one tick.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `requested_applied_pose` | `(float, float, float)` | rad, rad, m | the pose the adapter proposed, carried so the consumer can see the reduction |
| `allowed_applied_pose` | `(float, float, float)` | rad, rad, m | the pose the adapter may write; each axis is `measured_pose` or `requested_applied_pose` |
| `held_axes` | tuple of `MastGuardAxis` | — | the axes held at the measurement |
| `status` | `MastGuardState` | — | the worst status among the axes |
| `reasons` | tuple of `MastGuardReason` | — | why, in the order the limits were checked |
| `measured_press_n` | float or absent, `>= 0` | N | the load the decision read |
| `soft_press_n` | float, `> 0` | N | the soft bound |
| `hard_press_n` | float, `> soft_press_n` | N | the hard bound |
| `named_scene_object_id` | string or absent | — | the scene object the keep-out held against |
| `minimum_clearance_m` | float | m | the smallest clearance the applied step leaves; negative when already inside |

### `MastGuardReport`

The reporting part of the decision. It carries the same fields as
`MastGuardDecision` plus `observed_at_s`, and it is what the policy observation,
the manual readout, the session log, and the cleaning result read. It is
published on every applied step, `FREE` included, so absence is never read as
"not clamped". A missing report is `UNKNOWN`, never `FREE`. It is a
notification, not an acknowledgement: publishing it does not authorize the step,
and clearing it does not release the clamp.

### `MastGuardParameters`

The confirmed mechanism values. The owner is
[the mechanism data models](../../../simulation/hardware-definition/data-models.md#mastguardparameters);
this feature keeps no second copy. The target's carrier clearance is
`BrushParameters.minimum_carrier_clearance_m`, and the boom's clearance to the
target's own members is `boom_clearance_m`, the same value the plan calls
`BOOM_CLEARANCE_M`.

## Enums

### `MastGuardAxis`

`YAW`, `ELEVATION`, `EXTENSION`. The guard orders them in that tuple.

### `MastGuardState`

`FREE`, `KEEP_OUT`, `PRESS_SOFT`, `PRESS_HARD`, `CHANNEL_UNAVAILABLE`. The
status is the clamp. `NO_TARGET` and `KEEP_OUT_UNKNOWN` are reasons, not states:
the first leaves the step free, the second holds it as `CHANNEL_UNAVAILABLE`.

### `MastGuardReason`

`NONE`, `GENERAL_WALL`, `WINDOW_RETURN`, `SILL`, `LINTEL`, `SCENE_OBJECT`,
`PRESS_SOFT`, `PRESS_HARD`, `NO_LOAD_CHANNEL`, `KEEP_OUT_UNKNOWN`, `NO_TARGET`.

### `MastGuardSurface`

`GENERAL_WALL`, `WINDOW_RETURN`, `SILL`, `LINTEL`, `SCENE_OBJECT`, `TARGET`.

### `MastPressChannel`

`TUFT_FORCE`, `CONTACT_FORCE`, `CARRIER_GAP`, `EFFORT_RESIDUAL`. `TUFT_FORCE` is
the simulator's exact tuft load. `CONTACT_FORCE` is a direct 3-axis contact
sensor at the brush mount, and it is the primary real-machine channel because
it does not depend on the `5 mm` head-position error at `6.5 m`. `CARRIER_GAP`
is the brush-pose carrier gap, which derives the compression and then the force
from the brush stiffness; it is a fallback, not the soft-bound channel at
second-floor reach. `EFFORT_RESIDUAL` is the measured effort minus
`no_pressure_effort_n`; it is the second fallback.

### `MastKeepOutSource`

`SCENE`, `ESTIMATED_MAP`.

## Invariants

- The keep-out test runs before the press test. A step held by the keep-out is
  not also reported as a press.
- `allowed_applied_pose` is `measured_pose` or `requested_applied_pose` on every
  axis. A held axis is exactly `measured_pose`.
- A target pane or frame member is exempt for the tips only. The boom and the
  head are tested against it.
- `MastPressObservation.valid` is false when the channel is missing, older than
  `maximum_channel_age_s`, or future-dated. A false value is never zero load,
  and its `contact_normal` is never used: the guard holds the axes with a
  component into the target pane's face and allows the away step; with no
  target pane it holds every axis.
- An empty keep-out set is never clear. It holds every axis and reports
  `CHANNEL_UNAVAILABLE` with `KEEP_OUT_UNKNOWN`.
- A measured pose that is already inside a clearance passes only a step that
  increases the minimum clearance.
- The only memory carried between ticks is `MastGuardLatch`. The keep-out has no
  hysteresis; the soft press releases at `press_hysteresis_n` and
  `compression_hysteresis_m` below the bound that engaged it.
- All times are simulation time. Wall-clock time is never read.
- No data model carries an untyped dictionary.
- The guard has no phase and no waypoint input. It is a per-tick function of the
  measured pose, the proposed step, the keep-out set, the press input, and
  its own latch. A phase or a waypoint belongs to the executor or the planner;
  the guard evaluates the step.
