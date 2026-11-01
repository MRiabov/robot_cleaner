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
| elevation | `mast_trunnion`, revolute `mast_elevation` about `+Y`, joint stops `0` to `1.047 rad` | forward tilt from vertical; `0` is the stowed upright pose, and `0.18` to `1.047 rad` is the `30` to `80` degree working band above the ground ([hardware ADR 07](../../hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)); `0.18 m` pivot height |
| extension | `mast_boom` and four prismatic extension joints, `0..1.25 m` each | four sections, `0.20 m` overlap at full travel, one `0..5 m` semantic coordinate |
| passive bending | five station pairs of revolute `mast_elastic_y_n` and `mast_elastic_x_n`, limits `±0.20 rad` | ten passive coordinates with fixed topology |
| cleaning head | `cleaning_head`, `brush_tuft_face` | rigid carrier; the brush face points along the front-elevation normal |
| outriggers | `stabilizer_left`, `stabilizer_right` prismatic `0..0.30 m`, `stabilizer_*_leg`, `stabilizer_*_foot` | `0.305 rad` down, `45` degrees outward, `0.06 m` foot |
| cameras | `front_chassis_camera`, `rear_chassis_camera`, `elevated_camera`, `cleaning_head_camera` | four named frames, rear one turned to face backwards, elevated one on a `0.25 m` prismatic extension |
| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision, no inertial claim |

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
| yaw | `-1.57` to `1.57 rad` | `0.30 rad/s` | `100 N` | `0.01 rad` |
| elevation | `0` to `1.047 rad`: the stowed pose, then the `10` to `60` degrees of tilt from vertical that put the boom in its `30` to `80` degree band above the ground ([hardware ADR 07](../../hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)) | `0.20 rad/s` | `100 N` | `0.01 rad` |
| extension | `0` to `5 m` semantic, `1.25 m` per joint, the topmost joint first ([ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first)) | `0.60 m/s` | `200`, `160`, `120`, `80 N` | `0.01 m` |
| outriggers | `0` to `0.30 m`, mirrored | `0.12 m/s` | `300 N` each | `0.005 m` |

`stabilizer_support_target_m` is `0.285 m`, below the `0.30 m` travel limit, so
a deployed leg presses into the ground instead of running out of stroke.
`maximum_base_drift_m` and `maximum_tilt_rad` bound the chassis during the
articulation sequence.

### `BrushParameters`

The versioned brush geometry, compliance, capability, and acceptance set.

| Field | Value | Meaning |
| --- | --- | --- |
| `brush_size_m` | `0.060` by `0.380` by `0.120` | depth, width, and height of the brush |
| `backing_layer_thickness_m` | `0.026` | attachment layer inside the rigid carrier |
| `particle_size_m`, `maximum_particles` | `0.050`, `500` | the coarse volume's resolution ceiling |
| `density_kg_m3`, `static_friction`, `kinetic_friction` | `115.0`, `0.45`, `0.35` | P0 contact estimates |
| compliance and relaxation | stretch `2.0e-5`, bending `2.0e-5`, volume `2.0e-5`; relaxation `0.2` each | how the volume deforms and settles |
| iterations | stretch `4`, bending `1`, volume `2` | solver effort |
| `minimum_compression_m`, `maximum_compression_m` | `0.002`, `0.020` | accepted compression against a pane |
| `minimum_carrier_clearance_m` | `0.002` | the rigid carrier never touches the glass |
| `maximum_recovery_error_m`, `maximum_attachment_error_m` | `0.002`, `0.001` | recovery and attachment after release |
| `hold_time_s`, `recovery_time_s` | `0.5`, `1.0` | dwell and recovery windows |
| `rest_elevation_rad`, `contact_elevation_rad` | `0.08`, `0.099` | mast tilt before and during contact |
| `maximum_base_drift_m`, `maximum_tilt_rad` | `0.02`, `0.0873` | chassis bounds during contact |

`revision` names the set that a run keeps, and `BrushCapabilityMode` states
whether the run carried compliant contact at all.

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

## Enums

| Enum | Values | Meaning |
| --- | --- | --- |
| `ActuatorId` | `chassis.linear`, `chassis.angular`, `mast.yaw`, `mast.elevation`, `mast.extension`, `stabilizer.left`, `stabilizer.right`, `camera.elevated.extension` | the actuators an actuator command may address |
| `SensorId` | `chassis.pose`, `chassis.velocity`, `joints.position`, the four wheel contacts, `stabilizer.left.contact`, `stabilizer.right.contact`, `chassis.contact`, and the four camera frames | the measured values and contacts a runtime state snapshot carries |
| `SimulationFaultCode` | `JOINT_LIMIT`, `ACTUATOR_LIMIT`, `MODEL_CONTRACT`, `ELASTIC_MAST_EXCESSIVE_DEFLECTION`, `ELASTIC_MAST_INVALID_MECHANICS`, `ELASTIC_MAST_NON_RECOVERY` | the faults the mechanism can raise |
| `BrushCapabilityMode` | `visual_only`, `soft_contact` | whether the run carries a compliant brush |
| `ElasticMastRepresentation` | `reduced_rigid_beam` | the selected passive mechanics |
| `ElasticMastFaultCode` | `excessive_deflection`, `invalid_mechanics`, `non_recovery` | the mast faults before they are mapped to a simulation fault |

## Invariants

- Exactly one description file exists. Xacro may generate it later; a second
  hand-maintained copy in another format is refused.
- Every link that propels, supports, contacts, or constrains the robot carries
  non-empty collision geometry, a finite mass, and a positive-definite inertia.
  Every visual-only link is named in the visual-only list.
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
