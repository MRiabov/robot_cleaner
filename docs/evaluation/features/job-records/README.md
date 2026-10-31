# Job records

## What this is

The accounting side of a job attempt: the job record, the episode trace, the
experiment result record, and the three readers. They keep a model-backed
decision honest about what it did and did not prove.

| Term | What it is |
| --- | --- |
| [Job record](data-models.md#job-record) | one durable row per attempt: how it ended, why, and whether it counts |
| [Episode trace](data-models.md#episode-trace) | the append-only, hash-chained, replayable trace of the attempt |
| [Experiment result record](data-models.md#experiment-result-record) | the separate answers one model-backed decision must give |
| [Record reader](data-models.md#record-reader) | which of the policy, training, or the evaluator may read a stored result |

The feature owns the shape of those stored results, the rule that a missing
answer stays missing, and the physical separation that keeps the evaluator's
answer out of the policy's hands. It does not own running the attempt, the
scene's job specification, the policy qualification suite, or the one-run rule;
those belong to the runtime, the scene, and
[policy qualification](../policy-qualification/README.md).

`architecture.md` is not separate because
[the epic architecture](../../architecture.md) holds the flow from attempt to
result, and `storage.md` holds where each stored result is written.
`contract.md` holds the published data models for the stored results, including
the episode trace that the simulation handoff writes. `behaviour.md` is not
applicable: nothing here is visible to a person or moves the machine.

### What one model-backed decision must answer

A model-backed decision produces one experiment result record. It answers these
independently. Collapsing them is how a plumbing success becomes a capability
claim.

1. Did the prediction invocation complete?
2. Was the output correct for the declared model-backed responsibility?
3. Did it change a policy decision?
4. Did the runtime accept or reject the resulting policy proposal?
5. Did the evaluated job succeed, fail, stay incomplete, or go unevaluated?

Each answer is present, including "not evaluated" when the attempt never reached
that question. A timed-out invocation records the timeout, leaves quality and
policy effect unevaluated, and still records how the job ended.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Contract](contract.md)
- [Storage](storage.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Decisions](ADR.md)

## Consumes

| Data model | Producer |
| --- | --- |
| [Job specification](../../../glossary.md#job-specification) | the scene, with the job |
| `openings` models | `src/robot_cleaner/simulation/scene/features/openings/models.py`, the scene epic |
| [`PolicyObservation`](../../../runtime/features/control-loop/data-models.md) | the runtime control loop |
| `CommandResult` and its [command rejection reason](../../../glossary.md#command-rejection-reason) | the runtime |
| `RuntimeEvent`, `RuntimeFault`, and the cleaning faults | the runtime |
| `ProviderKind`, the prediction origin | [policy](../../../policy/architecture.md) |
| step index and simulation time | the simulator backend, through the runtime |

## Owns

- `JobEvaluation` and `JobOutcome`.
- `ExperimentResultRecord`, `ExperimentProvenance`, and the invocation,
  capability, policy-effect, and authorization results that answer the five
  questions.
- `RawTrace`, `RawTraceRecord`, and `TraceIdentity`.
- the three reader types and their authorized join.
