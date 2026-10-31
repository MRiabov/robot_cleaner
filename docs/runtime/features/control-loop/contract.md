# Control loop contract

## Published data models

| Data model | Module | Consumer |
| --- | --- | --- |
| `RuntimeObservation`, `SafetyInputs` | `runtime/features/control_loop/models/runtime_snapshot.py` | [command authorization](../command-authorization/README.md) and every simulator backend adapter |
| `PolicyObservation`, `ObservationIdentity`, `CameraCalibration`, `ObservationChannel`, `SensorChannelCapture`, `MeasuredRobotState` | `runtime/features/control_loop/models/policy_observation.py` | the policy epic and the evaluation epic |
| `ChannelState`, `SensorCaptureStatus`, `ObservationChannelReason` | `runtime/features/control_loop/models/policy_observation.py` | the policy epic, for reading a missing or failed channel |

The policy imports the policy observation module and links here for the field
semantics. It does not wrap the policy observation in a second type of its own,
because a wrapper is where a truth field gets added.

## Published functions

| Function | Module | Consumer |
| --- | --- | --- |
| `RuntimeEnvironment`, the five-function port | `runtime/features/control_loop/contract/simulator_backend.py` | `FakeEnvironment` and the simulator backend adapter |
| `SimulationClock`, the `now_s` view | `runtime/features/control_loop/contract/clock.py` | every scenario and the adapters |

The port is the only way the runtime reaches a machine, so an adapter that
implements it can be swapped without touching the loop. The policy observation
binding itself lives in the simulation epic and is not published from here.

## Do not publish

- The revision counter behind `RuntimeObservation.sequence_id`. It is advanced
  by the runtime, and a consumer that could set it could make two different
  steps look like one.
- Any exact chassis transform, joint target, spawn transform, or job
  specification field. The policy observation is defined by what it omits, and
  each of those omissions is what a learned perception component is being asked
  to infer.
- The capture reference paths. A consumer reads a channel through the binding,
  not by opening the file the reference names.
