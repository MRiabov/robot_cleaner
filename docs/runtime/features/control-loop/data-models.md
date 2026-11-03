# Control loop data models

## Models

### `RuntimeObservation`

The [runtime state snapshot](../../../glossary.md#runtime-state-snapshot): what
the runtime knows about itself at one step, as the safety check reads it.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `sequence_id` | integer, `>= 0` | — | revision, incremented whenever the authoritative runtime values change |
| `simulation_time_s` | float, `>= 0` | s | the step this snapshot describes |
| `workflow_state` | `WorkflowState` | — | where the job stands |
| `physical_mode` | `PhysicalMode` | — | which actuators may move |
| `e_stop_active` | bool | — | whether the emergency stop is asserted |

### `SafetyInputs`

The measured safety input the adapter supplies each step.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `observed_at_s` | float, `>= 0` | s | simulation time of the measurement |
| `mast_head_mobility_safe` | bool | — | the mast is contracted and the head is parked |
| `stabilizers_retracted` | bool | — | both outriggers are retracted |
| `chassis_stationary` | bool | — | measured chassis speed is zero |
| `drive_hold_engaged` | bool | — | the parking brake or fail-safe drive hold is engaged |
| `front_stabilizers_deployed` | bool | — | both front outriggers are deployed |
| `left_support_load_n` | float, `>= 0` | N | measured load on the left front outrigger |
| `right_support_load_n` | float, `>= 0` | N | measured load on the right front outrigger |
| `tilt_roll_rad`, `tilt_pitch_rad` | float, `-pi/2` to `pi/2` | rad | measured chassis attitude from the IMU ([hardware ADR 17](../../../hardware/ADR.md#17-the-machine-measures-its-own-tilt)) |
| `tilt_observed_at_s` | float, `>= 0` or absent | s | simulation time of the tilt sample; absent means there is no measurement and mast operation is refused |

### `ObservationIdentity`

What one policy observation is anchored to: the configuration digests of the
scene and the OpenUSD stage, the sidecar and runtime-mapping digests, the
sensor-rig revision, the scene id, the sequence, and the simulation time.

### `CameraCalibration`

`sensor_id`, the four frame ids, the image size in pixels, the focal length and
principal point in pixels, and the calibrated extrinsics as a
`robot_from_sensor` translation in metres and a `wxyz` quaternion. It is a
calibration, not a pose in the simulator world frame.

### `ObservationChannel`

| Field | Type | Meaning |
| --- | --- | --- |
| `channel_state` | `ChannelState` | whether this channel is usable at this step |
| `reference` | string or absent | where the captured channel data is kept; present only when available |
| `captured_at_s` | float or absent | simulation time of the capture; present only when available |
| `reason_code` | `ObservationChannelReason` or absent | why a failed channel failed |

### `SensorChannelCapture`

The adapter's raw outcome before freshness is decided: a `SensorCaptureStatus`,
the same optional reference and timestamp, and an optional reason code.

### `MeasuredRobotState`

Chassis linear and angular velocity in m/s and rad/s, measured joint positions
in rad and m keyed by actuator identifier, measured contacts keyed by sensor
identifier, the blocked mast axes, and the last
[mast guardrail report](../mast-guardrail/data-models.md#mastguardrailreport).
It carries no chassis transform. The mast guardrail report is published every
step, `FREE` included, and a missing report is `UNKNOWN`, never `FREE`. It is a
notification: a policy may condition on it, but it does not authorize the step
and clearing it does not release the clamp.

### `PolicyObservation`

One calibrated multi-channel policy input frame: `schema_revision`,
`identity`, `calibration`, `localization`, `measured_robot_state`, and the four
channels `rgb`, `depth`, `semantic`, and `normal`.

## Enums

`ChannelState`: `AVAILABLE`, `MISSING`, `OCCLUDED`, `UNSUPPORTED`, `STALE`,
`FAILED`. Owned by `runtime/features/control_loop/models/policy_observation.py`.

`SensorCaptureStatus`: `AVAILABLE`, `MISSING`, `OCCLUDED`, `UNSUPPORTED`,
`FAILED`, the raw adapter outcome before staleness is decided.

`ObservationChannelReason`: `OBS_CAPTURE_FAILED`, `OBS_CAPTURE_TIMEOUT`,
`OBS_INVALID_PAYLOAD`, `OBS_VIEW_OCCLUDED`, `OBS_SENSOR_UNSUPPORTED`,
`OBS_PAYLOAD_MISSING`, `OBS_CAPTURE_STALE`. Only the first three may accompany
`FAILED`.

## Invariants

- An available channel carries a reference and a timestamp and no reason code. A
  channel that is not available carries neither a reference nor a timestamp.
- A `FAILED` channel carries one of the three failure reasons; an adapter
  exception never becomes a reason code.
- Every available channel shares the policy observation's `simulation_time_s`,
  and the localization estimate is not dated after it.
- The localization frame equals the calibration's job site frame.
- The `SafetyInputs` fields that authorize mast operation — drive hold,
  outrigger deployment, and both measured loads — default to the value that
  refuses it, so a partly filled data model cannot authorize mast motion.
- Time in every data model is simulation time in seconds. No field holds
  wall-clock time.
