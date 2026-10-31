# Command authorization contract

## Published data models

| Data model | Module | Consumer |
| --- | --- | --- |
| `DriveVelocityCommand`, `MastPositionCommand`, `MastVelocityCommand`, `WaterSetCommand` | `runtime/features/command_authorization/models/commands.py` | policy navigation, the [control loop](../control-loop/README.md), the simulator backend adapter |
| `CommandResult`, `ActuatorCommandResult` | `runtime/features/command_authorization/models/results.py` | the command-line scenarios and the [evaluation epic](../../../evaluation/README.md) |
| `CommandRejectionReason` | `runtime/features/command_authorization/models/faults.py` | policy navigation, the [evaluation epic](../../../evaluation/README.md) |
| `WorkflowState`, `PhysicalMode` | `runtime/features/command_authorization/models/workflow_state.py` | every epic that reads a [runtime state snapshot](../../../glossary.md#runtime-state-snapshot) |

A consumer imports the module named above and links here for the fields; it
never copies a bound or a reason code into its own document.

## Published functions

| Function | Module | Consumer |
| --- | --- | --- |
| `RuntimeController.execute_drive`, `execute_mast`, `execute_mast_velocity`, `execute_water` | `runtime/features/command_authorization/controller.py` | policy navigation and the job scenarios |
| `RuntimeController.pause`, `resume`, `abort`, `activate_e_stop`, `reset_e_stop` | `runtime/features/command_authorization/controller.py` | the local control panel and the cleaning workflow |
| `RuntimeController.select_control_source`, `enable_remote_control`, `disable_remote_control` | `runtime/features/command_authorization/controller.py` | the local control panel |

Each execution function returns either the adapter's typed result or a
`CommandRejectionReason`, and never both.

## Do not publish

- `RuntimeSafetyGate` itself. The check is reached through the controller, so a
  consumer cannot accept an actuator command the controller would have refused.
- The accepted-sequence counter and the keepalive timestamp. They are the
  controller's memory, and a consumer that could reset them could resend a
  sequence.
- `PHYSICAL_MODE_TRANSITIONS` and the workflow transition table. A consumer
  requests a transition and reads the outcome; it does not write a transition
  table of its own.
