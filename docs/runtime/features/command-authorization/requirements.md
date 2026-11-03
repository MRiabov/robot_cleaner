# Command authorization requirements

## Outcome

Every [actuator command](../../../glossary.md#actuator-command) either passes
one ordered check and reaches the adapter, or is refused with exactly one reason
code and a runtime event. Chassis drive and mast operation never hold persistent
targets at the same time.

## Requirements

| # | Requirement | Product requirement |
| --- | --- | --- |
| 1 | The check answers with acceptance or with one `CommandRejectionReason`, and it stops at the first failed check. | — |
| 2 | An active emergency stop rejects every actuator command from every workflow state. | AUT-002 |
| 3 | An actuator command whose operator is not the active one is rejected. | — |
| 4 | An actuator command older than 0.5 s of simulation time, or dated in the future, is rejected. | — |
| 5 | An actuator command whose sequence is not above the last accepted one is rejected, and acceptance remembers the sequence. | — |
| 6 | Drive is rejected outside `MOBILITY`, with the mast not contracted in its travel pose, with the cleaning head not parked, or with either outrigger not retracted. | MOB-009 |
| 7 | Mast position, mast velocity, and water are rejected until the chassis is stationary, drive hold is engaged, both front outriggers are deployed, and each carries at least 50 N of measured load. | ARM-011 |
| 8 | Water may be enabled only while the workflow state is `CLEANING`. | CLN-005 |
| 9 | The physical mode exposes mobility, stabilizing, mast operation, controlled recovery, and fault lockout, and a transition that skips its interlock is refused. | MOB-010 |
| 10 | A refusal leaves the machine's current motion unchanged and never reaches the adapter. | AUT-010 |
| 11 | Mast operation is not entered without an installed work area that carries at least one mast guardrail keep-out volume; the transition is refused with `MAST_PRECONDITIONS_NOT_MET`. | — |

The two precondition sets are the exclusion. Drive requires the mast parked and
the outriggers retracted; mast operation requires the outriggers deployed and
loaded. No actuator command can satisfy both, so the chassis cannot drive while
the mast works.

## Acceptance

### A fresh physical mode lets drive reach the adapter

- Given a workflow state of `MANUAL`, physical mode `MOBILITY`, a safety input
  taken at the current simulation time, the mast parked, and both outriggers
  retracted.
- When a `DriveVelocityCommand` with the next sequence id arrives.
- Then the adapter receives it, the result is `SUCCEEDED`, and the sequence is
  remembered.

### Given a stale actuator command, when it arrives, then nothing reaches the adapter

- Given the same workflow state and physical mode, and a `DriveVelocityCommand`
  issued 0.6 simulated
  seconds before the check runs.
- When the check runs.
- Then it returns `STALE_COMMAND`, the adapter receives no actuator command, and
  a `runtime.command_rejected` event carries the reason.

### Given one outrigger under load, a mast actuator command is refused

- Given physical mode `MAST_OPERATION`, a stationary chassis, engaged drive
  hold, and 40 N on the left outrigger.
- When a `MastPositionCommand` arrives.
- Then it returns `MAST_PRECONDITION_FAILED` and the adapter receives nothing.

### Given deployed outriggers, a drive actuator command is refused

- Given physical mode `MOBILITY` and an outrigger still deployed.
- When a `DriveVelocityCommand` arrives.
- Then it returns `DRIVE_PRECONDITION_FAILED`.

### Given a replayed sequence, when it arrives, then it is refused

- Given an accepted actuator command with sequence 7.
- When another actuator command arrives with sequence 7.
- Then it returns `SEQUENCE_OUT_OF_ORDER`.

### A remote operator without control is refused

- Given the active operator is local.
- When an actuator command labelled `REMOTE` arrives.
- Then it returns `UNAUTHORIZED_ACTOR`.

### Given an active emergency stop, any actuator command is refused

- Given the emergency stop is asserted from any workflow state.
- When any of the four actuator command types arrives.
- Then each returns `E_STOP_ACTIVE`, and drive, mast, and water are halted
  before the check answers.

## Out of scope

- Accounts, credentials, and remote session security, which are P2 supervision
  concerns. Local, remote, and autonomy are authority labels with precedence.
- The physical firmware interlocks and the motor controllers. P0 represents the
  measured parked-assembly check inside the adapter.
- Whether a pose the check accepts is physically stable; that is
  [stability](../stability/requirements.md).
