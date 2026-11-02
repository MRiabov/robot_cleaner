# Command authorization data models

## Models

### `SemanticCommand`

The metadata every actuator command carries. The four actuator commands below
extend it.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `sequence_id` | integer, `> 0` | — | the position of this actuator command in its actor's stream |
| `issued_at_s` | float, `>= 0` | s | simulation time at which the actor issued it |
| `authority` | `CommandAuthority` | — | the control source that issued it |

### `DriveVelocityCommand`

| Field | Type | Unit | Bounds |
| --- | --- | --- | --- |
| `linear_velocity_mps` | float | m/s | `-1.0` to `1.0` |
| `angular_velocity_radps` | float | rad/s | `-1.5` to `1.5` |

Zero on both fields is an explicit stop, not a missing request.

### `MastPositionCommand`

| Field | Type | Unit | Bounds |
| --- | --- | --- | --- |
| `yaw_rad` | float | rad | `-3.14` to `3.14` |
| `elevation_rad` | float | rad | `0.0` to `1.57` |
| `extension_m` | float | m | `0.0` to `6.0` |

An accepted position actuator command is a bounded request that completes from
measured terminal position and residual speed; returning does not by itself mean
the mechanism arrived.

### `MastVelocityCommand`

| Field | Type | Unit | Bounds |
| --- | --- | --- | --- |
| `yaw_velocity_radps` | float | rad/s | `-0.30` to `0.30` |
| `elevation_velocity_radps` | float | rad/s | `-0.20` to `0.20` |
| `extension_velocity_mps` | float | m/s | `-0.60` to `0.60` |

A zero target holds the latest installed target rather than a position.

### `WaterSetCommand`

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | — | water flow on or off |

### `CommandResult` and `ActuatorCommandResult`

The adapter's acknowledgement, which is the only account of what happened.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `command_sequence_id` | integer, `> 0` | — | the actuator command this answers |
| `completed_at_s` | float, `>= 0` | s | simulation time of the acknowledgement |
| `applied_linear_velocity_mps` | float | m/s | drive only: what the adapter applied |
| `applied_angular_velocity_radps` | float | rad/s | drive only: what the adapter applied |
| `command_type` | string | — | non-drive only: which actuator path ran |
| `status` | `SUCCEEDED` or `REJECTED` | — | the outcome the runtime acts on |
| `failure_reason` | string or absent | — | the measured disagreement behind a rejection |

## Enums

### `WorkflowState`

Owned by `runtime/features/command_authorization/models/workflow_state.py`. The
nine values are `BOOTING`, `DISABLED`, `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`,
`CLEANING`, `PAUSED`, `FAULT`, and `E_STOP`, and the
[glossary](../../../glossary.md#workflow-state) owns what each one means. The
workflow states that admit motion are `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`,
and `CLEANING`.

### `PhysicalMode`

Owned by `runtime/features/command_authorization/models/workflow_state.py`.
`TRANSPORT` admits no powered movement, `MOBILITY` admits chassis drive,
`STABILIZING` admits outrigger deployment, `MAST_OPERATION` admits mast and
water, `CONTROLLED_RECOVERY` admits only the subset the active recovery
procedure names, and `FAULT_LOCKOUT` admits nothing except a separately
validated emergency response.

### `CommandAuthority`

`LOCAL`, `REMOTE`, `AUTONOMY`. Owned by
`runtime/features/command_authorization/models/commands.py`.

### `CommandRejectionReason`

Owned by `runtime/features/command_authorization/models/faults.py`. Each value
names the one check that refused, in the order the check runs.

| Value | The check that refused |
| --- | --- |
| `E_STOP_ACTIVE` | the emergency stop is asserted |
| `UNAUTHORIZED_ACTOR` | the actor does not hold the active control source |
| `STALE_COMMAND` | the actuator command is older than 0.5 s or future-dated |
| `MISSING_SAFETY_OBSERVATION` | no safety input was supplied |
| `STALE_OBSERVATION` | the safety input is older than 0.5 s or future-dated |
| `SEQUENCE_OUT_OF_ORDER` | the sequence is not above the last accepted one |
| `INVALID_PHYSICAL_MODE` | the physical mode does not admit this actuator |
| `INVALID_WORKFLOW_STATE` | the workflow state does not admit motion, or water is enabled outside `CLEANING` |
| `DRIVE_PRECONDITION_FAILED` | the mast, head, or an outrigger is not in its mobility hold |
| `MAST_PRECONDITION_FAILED` | the chassis is not stationary and held, an outrigger is not deployed and loaded, or the tilt is not current and safe |
| `MISSING_TILT` | no measured chassis tilt was supplied |
| `STALE_TILT` | the measured tilt is older than `0.1 s` or future-dated |
| `UNSAFE_TILT` | the measured roll or pitch exceeds the accepted `0.12 rad` slope |
| `WATCHDOG_EXPIRED` | the keepalive expired while motion was active; the expiry itself is recorded as `runtime.watchdog_timeout` |

## Invariants

- Every value is bounded by its data model, so a value outside its bound never
  becomes an actuator command, and the runtime never clamps one into range.
- Time is simulation time in seconds. Wall-clock time is never compared with a
  field of these models.
- A refusal carries exactly one reason code. The check stops at the first
  failure, and a second failure that was not reached is not recorded.
- Acceptance remembers the sequence, and the next actuator command from any
  actor must be higher. Sequence numbers are not reused after a refusal,
  because a refusal does not consume one.
- The actor of an accepted actuator command equals the active control source.
  Selecting a different source halts persistent actuation before the new source
  can be accepted.
