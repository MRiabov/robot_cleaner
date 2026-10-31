# Command authorization file trees

## Owned

- `src/robot_cleaner/runtime/safety/authorization.py::RuntimeSafetyGate`: the
  ordered check and the accepted-sequence memory.
- `src/robot_cleaner/runtime/control/controller.py::RuntimeController`: applies
  the check, dispatches an accepted actuator command, and owns the halt paths.
- `src/robot_cleaner/contracts/control/commands.py`: the four actuator command
  data models and their `authority` label.
- `src/robot_cleaner/contracts/control/state.py`: `WorkflowState` and
  `PhysicalMode`, and the permitted transitions in
  `runtime/control/state_machine.py`.
- `src/robot_cleaner/contracts/control/results.py`: `CommandResult` and
  `ActuatorCommandResult`.
- `src/robot_cleaner/contracts/control/faults.py::CommandRejectionReason`: the
  reason codes.
- `tests/general/simulation/test_safety_authority.py`: the authority and
  interlock tests.
- `tests/general/orchestration/test_runtime_command_lifecycle.py`: the actuator
  command lifecycle and persisted-stream tests.

## Documents

| Document | Holds |
| --- | --- |
| `README.md` | what the feature is, and what it consumes and owns |
| `requirements.md` | the ordered checks and the acceptance scenarios |
| `data-models.md` | the actuator commands, the results, and the reason codes |
| `contract.md` | what other features may import, and what they may not |
| `ADR.md` | the control-authority decision |
| `testing.md` | the end-to-end and integration tests |
| `verification.md` | the manual acceptance cases and their verdicts |
| `file-trees.md` | this file |

## Shared

- `src/robot_cleaner/contracts/control/observations.py` belongs to the control
  loop and is read here by the check.
- `src/robot_cleaner/runtime/telemetry/events.py` belongs to the epic; this
  feature emits events through it and never formats an event itself.
- `src/robot_cleaner/simulation/adapters/fake.py` and
  `src/robot_cleaner/simulation/genesis/runtime/adapter.py` implement the port
  from the simulation epic and are owned there.

## Generated

None. The persisted event streams under `<logs-dir>` are run output; their
event shape is owned by [safety review](../../safety-review.md).
