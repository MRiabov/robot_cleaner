# Job records contract

The data models this feature publishes to the epics that write an attempt. [Data
models](data-models.md) holds the fields; this file says what another epic may
import and what stays private.

## Published data models

| Data model | A consumer may |
| --- | --- |
| `JobEvaluation`, `JobOutcome` | read or write one attempt's outcome and whether it counts |
| `RawTrace`, `RawTraceRecord`, `TraceIdentity` | build the episode trace and read it back |
| `PolicyObservationRecord`, `TrainingTruthRecord`, `EvaluatorTruthRecord`, and `ObservationJoinKey` | read or write stored data through the reader the evaluator authorized |

The episode trace is why this contract exists. The simulation handoff writes it
from the events the runtime produces, and it imports the stored data instead of
defining it ([ADR 02](ADR.md#02-the-evaluator-owns-the-stored-result-format)).

## Published functions

None. A producer constructs the published data models directly. The reader join
is a data model, not a function this feature publishes.

## Do not publish

- The store: content-addressed roots, file arrangement, locking, and the
  four-root separation. [Storage](storage.md) owns it.
- The serializers, which only the evaluator uses.
- The policy qualification suite, the counted attempts, and the report
  arithmetic: [policy qualification](../policy-qualification/README.md) owns
  them.
