# Hardware definition data models

## Models

### Mechanism description

`p0_robot.urdf`. The one hand-maintained description of the robot, and the
source the simulator builds its articulated body from. It is a tree of links and
joints with metric dimensions, visual geometry, collision geometry, and explicit
inertias.

| Group | Links and joints | Notes |
| --- | --- | --- |
| chassis | `chassis` | `0.75 m` by `0.40 m` by `0.15 m` |
| drive | rear `wheel_rear_left`, `wheel_rear_right` on continuous axle joints, driven as a left and right wheel; front `wheel_front_left`, `wheel_front_right` on vertical swivels, with the wheel axle trailing the swivel by `0.04 m` | axle along `+Y`, `0.10 m` radius, `0.55 m` rear track, `0.63 m` front track, `0.42 m` wheelbase |
| yaw | `mast_yaw_base`, revolute `mast_yaw` about `+Z`, limits `±1.57 rad` | `0.19 m` turntable, `0.15 m` behind the chassis centre |
| elevation | `mast_trunnion`, revolute `mast_elevation` about `+Y`, joint stops `0.18` to `1.047 rad` | forward tilt from vertical; `0` is the coordinate's upright datum, not a reachable machine pose, and `0.18` to `1.047 rad` is the `30` to `80` degree working elevation band above the ground ([hardware ADR 15](../../hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band), [07](../../hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)); `0.18 m` pivot height |
| extension | `mast_boom` and four prismatic extension joints, `0..1.25 m` each | four sections, `0.20 m` overlap at full travel, one `0..5 m` semantic coordinate |
| passive bending | five station pairs of revolute `mast_elastic_y_n` and `mast_elastic_x_n`, limits `±0.20 rad` | ten passive coordinates with fixed topology |
| cleaning head | `cleaning_head`, `brush_carrier`, `tuft_*` with `bristle_*` | rigid link; the visible brush is a solid `0.0508 m` plastic quarter cylinder plus one bristle cluster on each spring-mounted tuft, built at MuJoCo build time, the carrier mesh is the geometry the head collides with, and the brush face points along the front-elevation normal |
| outriggers | `stabilizer_left`, `stabilizer_right` prismatic `0..0.30 m`, `stabilizer_*_leg`, `stabilizer_*_foot` | `0.305 rad` down, `45` degrees outward, `0.06 m` foot |
| cameras | `front_chassis_camera`, `rear_chassis_camera`, `elevated_camera`, `cleaning_head_camera` | four named frames, each housing carrying collision geometry and the lens standing proud as its only visual detail; rear one turned to face backwards, elevated one on a `0.25 m` prismatic extension, cleaning-head one on two collidable rods behind the head at the head's bottom edge, set back from the mast's forward edge, with a `120°` vertical field of view |
| inertial sensor | `chassis_imu` frame on the chassis, `chassis_imu_accelerometer` and `chassis_imu_gyroscope` | three-axis accelerometer and gyroscope, rigid to the chassis, fused into the measured tilt ([hardware ADR 17](../../hardware/ADR.md#17-the-machine-measures-its-own-tilt)) |
| visual only | elevation actuator body and rod, camera lenses, bristle clusters | no collision, no inertial claim |

Fields are metres, radians, kilograms, and seconds. `mast_elevation` is forward
tilt from vertical, not an angle above the ground, and the two are related by
`90` degrees minus the tilt
([ADR 05](ADR.md#05-mast-elevation-is-forward-tilt-from-vertical)). The file is
not a data model with a schema of its own: its shape is URDF, and its invariant
is name and structure.

### `WheelDriveParameters`

The versioned wheel geometry, contact, controller, and timing set for the drive.

| Field | Value | Meaning |
| --- | --- | --- |
| `wheel_radius_m` | `0.10` | rolling radius used by the drive conversion |
| `track_width_m` | `0.55` | left and right ground-contact centre spacing |
| `wheel_friction`, `ground_friction` | `0.30` | P0 contact estimate, not a measured tyre |
| `skid_steer_yaw_gain` | `1.50` | compensates the P0 contact response; not calibrated slip |
| `wheel_velocity_gain`, `wheel_torque_limit_nm` | `20.0`, `35.0` | per-wheel velocity servo and effort bound |
| `maximum_wheel_speed_rad_s`, `maximum_wheel_acceleration_rad_s2` | `4.0`, `10.0` | actuator command bounds and target ramp |
| `hold_position_gain`, `hold_velocity_gain` | `500.0`, `50.0` | parked-assembly hold while the mast is in use |
| `wheel_support_tolerance_m` | `0.002` | ground-gap tolerance behind the support check |
| `settle_time_s`, `command_time_s`, `stop_time_s` | `1.0`, `2.0`, `1.0` | phases of the wheel motion check |
| `initial_height_m` | `0.155` | reset height before settling |

The MuJoCo build replaces each wheel's flat cylinder contact with a rounded
tread ellipsoid of the same radius and width. The URDF keeps the cylindrical
geometry the mechanism review describes; the ellipsoid is a simulation contact
representation, because a line contact across the tyre scrubs a resisting yaw
moment that a point contact does not. The backend also walks the wheel target
toward its actuator command at `maximum_wheel_acceleration_rad_s2`, so an
instantaneous target does not pitch the rigid chassis enough to lift a caster.

### `ArticulationParameters`

The versioned controller set for mast yaw, elevation, extension, and the
outrigger pair. Each axis carries a lower and upper limit, a home, a maximum
target rate, a position and velocity gain, a force ceiling per joint, an arrival
tolerance, a residual-speed bound, a simulation-time timeout, and a target
margin below the hard limit.

| Axis | Limits | Rate | Force ceiling | Tolerance |
| --- | --- | ---: | ---: | ---: |
| yaw | `-1.57` to `1.57 rad` | `0.30 rad/s` | `100 N·m` | `0.01 rad` |
| elevation | `0.18` to `1.047 rad` ([hardware ADR 15](../../hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band)) | `0.20 rad/s` | `100 N·m` | `0.01 rad` |
| extension | `0` to `5 m` semantic, `1.25 m` per joint, the topmost joint first ([ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)) | `0.60 m/s` | `200`, `160`, `120`, `80 N` | `0.01 m` |
| outriggers | `0` to `0.30 m`, mirrored | `0.12 m/s` | `300 N` each | `0.005 m` |

`0.18` to `1.047 rad` is the `10` to `60` degrees of tilt from vertical that
puts the boom in its `30` to `80` degree working elevation band
([hardware ADR 07](../../hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground));
mobility is `0.26 rad` (`75` degrees above the ground). Each end is a
structural stop: a hardened joint limit plus a contact pair on the trunnion.

The rate is a bound the mechanism holds, not a suggestion. A mast position
actuator command installs a setpoint, and the backend slews toward it at the
axis rate, so a step larger than `rate × 0.01 s` becomes a ramp in the plant
instead of a displacement the joint cannot deliver. The reason is measured: the
elevation servo's ceiling is `100 N·m` against up to `64.4 kg·m²` of inertia at
full stroke, so a `0.45 rad` step saturated it and the arm coasted `0.4 rad`
past the target and through the joint limit, while a ramp at the axis rate
settled within `0.01 rad`.

`stabilizer_support_target_m` is `0.285 m`, below the `0.30 m` travel limit, so
a deployed leg presses into the ground instead of running out of stroke. A
deployed leg locks at the `0.24 m` deployment interlock, and the lock holds the
support pose and carries the support load
([hardware ADR 14](../../hardware/ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load),
[simulation ADR 09](ADR.md#09-the-simulated-outrigger-locks-when-deployed)), so
the outrigger's `300 N` force ceiling is a deployment ceiling and not a support
capacity. `maximum_base_drift_m` and `maximum_tilt_rad` bound the chassis during
the articulation sequence.

### `BrushParameters`

The versioned brush geometry, compliance, capability, and acceptance set.

| Field | Value | Meaning |
| --- | --- | --- |
| `tip_radius_m` | `0.127` | radius of the convex tip envelope (5 in) |
| `root_radius_m` | `0.0508` | radius of the carrier the tufts stand on (2 in), concentric with the envelope |
| `bristle_length_m` | `0.0762` | radial bristle between the two (3 in) |
| `carrier_arc_deg` | `90` | the carrier's quarter-cylinder section; it fixes the bed's extent |
| `bed_arc_length_m`, `bed_chord_m` | `0.200`, `0.180` | derived at the tip radius over `90` degrees |
| `end_face_tufts` | yes | both end faces carry a row leaning at the pane, which covers the pane edge |
| `end_face_tuft_fan_deg` | `20` | the end row's outward lean from the front normal; a bristle points at the glass, not along the carrier axis |
| `tuft_count`, `tuft_sphere_radius_m` | `40`, `0.006` | tufts and the sphere that stands for one bristle cluster |
| `tuft_stiffness_n_m`, `tuft_damping_ratio` | `100.0`, `0.5` | the compliance one tuft reports |
| `tuft_slide_travel_m` | `0.030` | the travel a tuft may compress along its own axis |
| tuft mass | `0.005 kg` | declared on the tuft body; the contact sphere and the bristle cluster carry none |
| `engaged_width_m(δ)` | `2√(2·tip_radius_m·δ)` | the contact patch at compression `δ`: `0.045`, `0.071`, `0.101`, and `0.143 m` at `0.002`, `0.005`, `0.010`, and `0.020 m` |
| `design_compression_m` | `0.005` | the plan's swath is drawn at this compression ([cleaning ADR 08](../../policy/features/cleaning/ADR.md#08-pane-coverage-credits-the-compression-the-pass-holds)) |
| `design_swath_width_m`, `design_swath_height_m` | `0.36`, `0.071` | the bed's length along its axis and the engaged width at the design compression |
| `minimum_compression_m`, `maximum_compression_m` | `0.002`, `0.020` | accepted compression against a pane |
| `maximum_tufts` | `40` | ROB-006's tuft budget; the fixed row and column arrangement must fit it |
| `minimum_carrier_clearance_m` | `0.002` | the rigid carrier never touches the glass |
| `maximum_recovery_error_m`, `maximum_attachment_error_m` | `0.002`, `0.001` | recovery and attachment after release |
| `hold_time_s`, `recovery_time_s` | `0.5`, `1.0` | dwell and recovery windows |
| `rest_elevation_rad`, `contact_elevation_rad` | `0.08`, `0.099` | mast tilt before and during contact |
| `maximum_base_drift_m`, `maximum_tilt_rad` | `0.02`, `0.0873` | chassis bounds during contact |

The bed has two envelopes and a run must keep them apart. The collision
envelope is the tip envelope — the `tip_radius_m` arc over `carrier_arc_deg`,
plus the tufts on the two end faces — and the contact envelope is
`engaged_width_m` on the curved face. A reach or clearance check uses the first,
and a pane-coverage plan uses the second
([hardware ADR 12](../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)).

`revision` names the set that a run keeps, and `BrushCapabilityMode` states
whether the run carried compliant contact at all. The earlier box-shaped
`brush_size_m` and the soft-body particle, relaxation, and iteration fields are
retired with the particle representation: a depth, width, and height do not
describe a convex bed, and the shipped brush is the tuft array below
([simulated brush](ADR.md#08-the-simulated-brush-is-a-convex-tuft-bed)).

### `ElasticMastParameters`

The versioned section, load, damping, and recovery set for the passive mast. The
reference section used by the mechanics decision:

| Quantity | Value |
| --- | --- |
| Tubes | five pultruded carbon tubes, `1.5 m` each |
| Outside diameters | `50`, `44`, `38`, `32`, `26 mm` |
| Wall | `1.0 mm` |
| Effective bending modulus | `125 GPa` |
| Density | `1550 kg/m³` |
| Extension | each tube starts `1.25 m` beyond the previous at full extension, `0.25 m` overlap, `6.5 m` reach, and the topmost tube takes the first stroke before the one below it ([hardware ADR 11](../../hardware/ADR.md#11-the-mast-extends-sequentially)) |
| Mass | tubes `1.351 kg`, scaled to the `1.5 kg` reference mast, plus a `0.5 kg` rigid head |

These values lie inside published pultruded-tube ranges. They are not a supplier
or laminate selection. The `4.5 kg` powered cable-mast case uses a separately
versioned `2.0 mm` wall section with distributed cable and drive mass, and is
never this unpowered reference relabelled. Its versioned assembly mass is
`4.5 kg`, which is the description's `2.25 kg` boom plus `0.72`, `0.63`, `0.54`,
and `0.36 kg` sections from the base up.

The load envelope:

| Limit | Value |
| --- | --- |
| Reference lateral tip load | `5 N` |
| Maximum validated lateral load | `10 N` |
| Maximum head displacement | `0.35 m` |
| Maximum reduced curvature | `0.08 rad/m` |
| Recovery after five seconds | within `0.010 m`, residual head speed below `0.010 m/s` |

`representation` selects the passive reduced rigid beam, `segment_count` is the
`26` segments of the stepped-beam reference, `damping_ratio` is `0.70`, and the
transverse load case combines a `2 N` tip contact component, a `3 N` orthogonal
lateral component, and a `0.15 N/m` distributed hose drag.

### `MastGuardrailParameters`

The versioned values the
[mast guardrail](../../runtime/features/mast-guardrail/README.md) enforces. This
section owns the numbers; the mast guardrail owns the behaviour.

| Field | Value | Meaning |
| --- | ---: | --- |
| `soft_press_n` | `10.0` | the cleaning press; the force a pass needs and no more |
| `hard_press_n` | `20.0` | the mechanism limit below the force that bends the mast or damages the glass, seal, or frame |
| `soft_compression_m` | `0.006` | the deepest-tuft backstop at the soft mast guardrail press limit |
| `hard_compression_m` | `0.012` | the deepest-tuft backstop at the hard mast guardrail press limit |
| `general_wall_clearance_m` | `0.10` | the perpendicular stand-off from a general wall or other property |
| `window_return_clearance_m` | `0.010` | the face clearance from a window-owned reveal, lintel, or sill |
| `boom_clearance_m` | `0.06` | the boom's clearance to the target window's own members, the same value the plan calls `BOOM_CLEARANCE_M` |
| `press_hysteresis_n` | `2.0` | the soft press releases this far below the bound that engaged it |
| `compression_hysteresis_m` | `0.001` | the soft compression backstop releases this far below the bound that engaged it |
| `maximum_channel_age_s` | `0.05` | the oldest load measurement the mast guardrail will press on |
| `height_ceiling_margin_m` | `0.30` | how far above the highest window top in the job the boom, head, or tips may reach |
| `status` | `PROVISIONAL` | replaced by the P2 brush-stiffness and seal/frame-wear measurement |

The force is the working limit and the compression is the mechanism backstop;
whichever is reached first holds. The published window-cleaning guidance gives a
cleaning rule, not a glass-fracture force, so the force values are a cleaning
and mechanism bound rather than a glass claim. The target's carrier clearance is
`BrushParameters.minimum_carrier_clearance_m`, not a second number here. The
hysteresis is the only memory the mast guardrail carries
([mast guardrail ADR 08](../../runtime/features/mast-guardrail/ADR.md#08-the-mast-guardrails-only-memory-is-the-press-release-latch));
the mast guardrail keep-out check has none.

## Enums

| Enum | Values | Meaning |
| --- | --- | --- |
| `ActuatorId` | `chassis.linear`, `chassis.angular`, `mast.yaw`, `mast.elevation`, `mast.extension`, `stabilizer.left`, `stabilizer.right`, `camera.elevated.extension` | the actuators an actuator command may address |
| `SensorId` | `chassis.pose`, `chassis.velocity`, `chassis.imu.accelerometer`, `chassis.imu.gyroscope`, `joints.position`, the four wheel contacts, `stabilizer.left.contact`, `stabilizer.right.contact`, `chassis.contact`, and the four camera frames | the measured values and contacts a runtime state snapshot carries |
| `SimulationFaultCode` | `JOINT_LIMIT`, `ACTUATOR_LIMIT`, `MODEL_CONTRACT`, `ELASTIC_MAST_EXCESSIVE_DEFLECTION`, `ELASTIC_MAST_INVALID_MECHANICS`, `ELASTIC_MAST_NON_RECOVERY` | the faults the mechanism can raise |
| `BrushCapabilityMode` | `visual_only`, `soft_contact` | whether the run carries a compliant brush |
| `ElasticMastRepresentation` | `reduced_rigid_beam` | the selected passive mechanics |
| `ElasticMastFaultCode` | `excessive_deflection`, `invalid_mechanics`, `non_recovery` | the mast faults before they are mapped to a simulation fault |

## Invariants

- Exactly one description file exists. Xacro may generate it later; a second
  hand-maintained copy in another format is refused.
- Every link that propels, supports, or constrains the robot carries non-empty
  collision geometry and a positive-definite inertia. Every link that can touch
  the scene carries collision geometry, including a camera housing and its
  support. A link's mass is the component list's, which places one mass body per
  chassis-rigid part and sets the moving bodies from the same rows; a camera
  link that declares no inertia takes its mass from the camera row. Every
  visual-only link is named in the visual-only list, and a visual-only link
  carries no mass.
- The joint names, limits, and axes in the description equal the limits the
  controller set declares, so a controller can never ask for a pose the
  mechanism does not have.
- Extension is one semantic coordinate in `0..5 m`, spent in sequence from the
  topmost joint down, and every joint stays inside `0..1.25 m`. The sum of the
  four joint values is the semantic coordinate.
- The outrigger support target stays inside the joint travel, and the retracted
  legs and feet stay inside the chassis shell.
- Passive bending coordinates are never assigned. They are outputs of the
  mechanics, and an assigned value is an invalid reading.
- Attitude is reported as roll, pitch, and yaw derived from the measured chassis
  quaternion about the robot axes, with one fixed sign convention: positive yaw
  is counter-clockwise about `+Z` seen from above. A second convention in a
  report makes two runs incomparable.
- A parameter set is versioned and recorded with any measurement that uses it.
  Two differently tuned copies of one mechanism are refused.
- A mass is either a documented target, a manufacturer quote, or a labelled P0
  estimate. None of them is a measured component mass, and a stability claim
  says which one it used.
