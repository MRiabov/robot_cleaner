# Command authorization

## What this is

The check that answers whether an
[actuator command](../../../glossary.md#actuator-command) may run. It runs
before an adapter sees the actuator command, it answers with one
`CommandRejectionReason` or with acceptance, and it is where the chassis-drive
and mast-operation exclusion is enforced.

The ordered checks are in [the requirements](requirements.md#requirements) and
the data models they read and return are in [the data models](data-models.md).
The lifecycle around the check is in the [runtime
architecture](../../architecture.md#flow).

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Contract](contract.md)
- [ADR](ADR.md)
- [Testing](testing.md)
- [Manual verification](manual-verification.md)
- [File trees](file-trees.md)

## Consumes

- `RuntimeObservation` and `SafetyInputs` from the [control
  loop](../control-loop/data-models.md): the snapshot and the measured safety
  input the check reads.
- `RuntimeEnvironment` and `SimulationClock` from the [control-loop
  contract](../control-loop/contract.md): the port the controller dispatches an
  accepted actuator command to, and the clock it timestamps with.
- `StabilityAssessment` from [stability](../stability/data-models.md), when the
  workflow asks whether a pose that passed this check is physically safe.

## Owns

- The four bounded actuator command data models, their adapter results, and
  `CommandRejectionReason`.
- The ordered check, the sequence rule, the freshness bounds it enforces, and
  the drive and mast preconditions.
- The two dimensions and their permitted transitions, in
  `runtime/features/command_authorization/transitions.py`.
- `RuntimeSafetyGate` and `RuntimeController`, the code that applies the check
  and dispatches an accepted actuator command.

There is no `architecture.md` here: the ordered checks are the requirements
table and the surrounding lifecycle is the epic's `## Flow`. There is no
`storage.md`: a refusal is a runtime event, and
[safety review](../../safety-review.md) owns that safety review. There is no
`behaviour.md`: what a person sees of this feature is the safety review.
