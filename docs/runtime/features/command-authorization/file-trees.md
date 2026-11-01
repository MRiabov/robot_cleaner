# Command authorization file trees

## Owned

- `src/robot_cleaner/runtime/features/command_authorization/authorization.py::RuntimeSafetyGate`:
  the ordered check and the accepted-sequence memory.
- `src/robot_cleaner/runtime/features/command_authorization/controller.py::RuntimeController`:
  applies the check, dispatches an accepted actuator command, and owns the halt
  paths.
- `src/robot_cleaner/runtime/features/command_authorization/models/commands.py`:
  the four actuator command data models and their `authority` label.
- `src/robot_cleaner/runtime/features/command_authorization/models/workflow_state.py`:
  `WorkflowState` and `PhysicalMode`, and the permitted transitions in
  `runtime/features/command_authorization/transitions.py`.
- `src/robot_cleaner/runtime/features/command_authorization/models/results.py`:
  `CommandResult` and `ActuatorCommandResult`.
- `src/robot_cleaner/runtime/features/command_authorization/models/faults.py::CommandRejectionReason`:
  the reason codes.
- `tests/general/runtime/features/command_authorization/test_safety_authority.py`:
  the authority and interlock tests.
- `tests/general/runtime/features/command_authorization/test_runtime_command_lifecycle.py`:
  the actuator command lifecycle and persisted-stream tests.

## Documents

| Document | Holds |
| --- | --- |
| `README.md` | what the feature is, and what it consumes and owns |
| `requirements.md` | the ordered checks and the acceptance scenarios |
| `data-models.md` | the actuator commands, the results, and the reason codes |
| `contract.md` | what other features may import, and what they may not |
| `ADR.md` | the control-authority decision |
| `testing.md` | the end-to-end and integration tests |
| `manual-verification.md` | the manual acceptance cases and their verdicts |
| `file-trees.md` | this file |

## Shared

- `src/robot_cleaner/runtime/features/control_loop/models/runtime_snapshot.py`
  belongs to the control loop and is read here by the check.
- `src/robot_cleaner/runtime/models.py` belongs to the epic; this
  feature emits events through it and never formats an event itself.
- `src/robot_cleaner/simulation/infrastructure/fakes/actuators.py` and
  `src/robot_cleaner/simulation/genesis/runtime/adapter.py` implement the port
  from the simulation epic and are owned there.

## Generated

None. The persisted event streams under `<logs-dir>` are run output; their
event shape is owned by [safety review](../../safety-review.md).
