# Control loop file trees

## Owned

- `src/robot_cleaner/runtime/features/control_loop/models/runtime_snapshot.py`:
  `RuntimeObservation` and `SafetyInputs`.
- `src/robot_cleaner/runtime/features/control_loop/models/policy_observation.py`:
  the `PolicyObservation` family, `ChannelState`, `SensorCaptureStatus`, and
  `ObservationChannelReason`.
- `src/robot_cleaner/runtime/features/control_loop/contract/simulator_backend.py`:
  the `RuntimeEnvironment` port.
- `src/robot_cleaner/runtime/features/control_loop/contract/clock.py`: the
  `SimulationClock` view.
- `tests/general/runtime/features/control_loop/test_policy_observation.py` and
  `tests/general/runtime/features/control_loop/test_observation_binding.py`: the
  policy observation contract tests.

## Documents

| Document | Holds |
| --- | --- |
| `README.md` | what the feature is, and what it consumes and owns |
| `requirements.md` | the rates, the snapshot rule, and the acceptance scenarios |
| `architecture.md` | the loop order and what crosses between the rates |
| `data-models.md` | the snapshot, the safety input, and the policy observation family |
| `contract.md` | what other features may import, and what they may not |
| `ADR.md` | the two-rate decision |
| `testing.md` | the end-to-end and integration tests |
| `file-trees.md` | this file |

## Shared

- `src/robot_cleaner/runtime/features/command_authorization/models/workflow_state.py`,
  `WorkflowState` and `PhysicalMode`, belongs to
  [command authorization](../command-authorization/file-trees.md) and appears
  here only as a field of `RuntimeObservation`.
- `src/robot_cleaner/simulation/bindings/observation_binding.py` builds one
  policy observation from an adapter sample. It lives in the simulation epic
  because it reads adapter captures; this feature owns the data model it
  produces.
- `src/robot_cleaner/simulation/environment/contracts.py` holds
  `SimulationObservation`, `ActuatorId`, and `SensorId`, the semantic names the
  loop reads. The simulation epic owns them.
- `src/robot_cleaner/runtime/models.py` belongs to the epic; the loop
  emits through it.
- `src/robot_cleaner/simulation/genesis/runtime/safety_schedule.py` and
  `step_loop.py` live in the Genesis backend and implement the two rates for
  that backend. The rule they implement is this feature's.

## Generated

None. The benchmark reports the [experiments](../../experiments/README.md) run
produces are run output under `artifacts/performance/` and are not tracked.
