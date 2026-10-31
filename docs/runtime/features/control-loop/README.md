# Control loop

## What this is

The loop that advances the runtime: one mechanism sample per simulation step,
one [runtime state snapshot](../../../glossary.md#runtime-state-snapshot) built
from it, one [policy observation](../../../glossary.md#policy-observation)
handed to the policy, and the fixed mechanism rate that keeps the actuator
command path thin.

The cadence, the loop order, and what crosses between the two rates are in
[the architecture](architecture.md). The data models it produces are in [the
data models](data-models.md).

## Read next

- [Requirements](requirements.md)
- [Architecture](architecture.md)
- [Data models](data-models.md)
- [Contract](contract.md)
- [ADR](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)

## Consumes

- `SimulationObservation`, the simulator-neutral sample the adapter returns, and
  the `SimulationClock` view of simulation time, both from the
  [simulation epic](../../../simulation/README.md).
- `WorkflowState` and `PhysicalMode` from [command
  authorization](../command-authorization/data-models.md), which the snapshot
  carries.
- `LocalizationEstimate` from [policy
  navigation](../../../policy/features/navigation/data-models.md), which the
  policy observation carries in its estimated frame.

## Owns

- The loop order, the two rates, the freshness bounds a cross-rate value
  carries, and the halt order within one step.
- `RuntimeObservation`, `SafetyInputs`, and the whole `PolicyObservation`
  family, including `ChannelState` and `ObservationChannelReason`.
- The `RuntimeEnvironment` and `SimulationClock` ports every adapter implements.

There is no `behaviour.md`: a person sees the loop only through the runtime
events it writes, and [safety review](../../safety-review.md) owns those. There
is no `storage.md`: the loop writes no stored result of its own beyond the
runtime event stream, which belongs to the epic.
