# Job records data models

The records this feature produces. The published index is
[general-architecture/data-models.md](../../../general-architecture/data-models.md);
the fields, units, values, and invariants are here.

## Models

### Job record

One durable row for one job attempt: how it ended, why, and the record that
shows what happened.

| Field | Holds |
| --- | --- |
| `attempt_id`, `job_id` | the attempt and the job it executed; the job id is absent when no job was evaluated |
| `outcome` | one `JobOutcome` |
| `terminal_event` | reference to the event that ended the attempt |
| `reason_codes` | the structured reasons, at least one unless the outcome is `SUCCEEDED` |
| `counted` | whether the attempt joins the counted job attempts, fixed from the job specification before the run |

### Episode trace

The append-only record of one episode, aligned on simulation time and replayable
to the same digests.

| Field | Holds |
| --- | --- |
| `trace_id`, `records` | the episode, and its ordered `RawTraceRecord` entries |
| `identity` | scene id, sensor id, sensor frame, frame, runtime mapping revision, and the inventory digests that bind the trace to one scene |
| `sequence_id`, `simulation_time_s` | monotonic step index and simulation time, never wall-clock time |
| `observation_reference`, `command_reference`, `command_result_reference`, `faults_reference`, `dynamic_events_reference` | content references to what happened at that step |

The record is `RawTrace`, one entry is `RawTraceRecord`, and its scene binding
is `TraceIdentity`. The feature publishes all three through
[the contract](contract.md), because the producer imports them rather than
defining them ([ADR 02](ADR.md#02-the-evaluator-owns-the-evidence-format)).

### Experiment record

One experiment, written once, answering the five questions about one
model-backed decision.

| Field | Holds |
| --- | --- |
| `schema_revision`, `record_id`, `experiment_id` | the record schema, the record, and the experiment |
| `provenance` | the revisions and inputs needed to repeat it |
| `invocation` | question 1: transport and execution of the prediction |
| `capability` | question 2: whether the output was correct for the declared responsibility |
| `policy_effect` | question 3: whether it changed a policy decision |
| `authorization` | question 4: what the runtime did with the resulting policy proposal |
| `job` | question 5: how the job ended |
| `artifacts` | the content identities persisted with the record |
| `provenance` revisions | `software_revision`, `scenario_revision`, `parameter_revision`, `policy_revision`, and `data_revision` where one applies |
| `provenance` inputs | `random_seed` for stochastic work, and the content identity of every input |
| `invocation` identity | `request_id`, `request_digest`, `invocation_id`, `invocation_digest`, and the prediction origin |
| `invocation` result | `status`, the output only when completed, the structured failure only when not, and finite `measured_latency_ms` |

### Record reader

Which of the three may read a record: the policy, training, or the evaluator.
Each has its own type, root, and serializer, and the join key is issued only to
the authorized pair. The rule is in
[record readers](../../../general-architecture/record-readers.md).

## Enums

| Enum | Values |
| --- | --- |
| `JobOutcome` | `SUCCEEDED`, `FAILED`, `INCOMPLETE`, `NOT_EVALUATED` |
| `CapabilityOutcome` | `PASS`, `FAIL`, `UNSUPPORTED`, `NOT_EVALUATED` |
| `PolicyEffectOutcome` | `CHANGED`, `UNCHANGED`, `NOT_EVALUATED` |
| `AuthorizationOutcome` | `ACCEPTED`, `ACCEPTED_WITH_LIMIT`, `REJECTED`, `STOPPED`, `SKIPPED`, `INTERVENTION_REQUIRED`, `MANUAL_FALLBACK_REQUIRED`, `NOT_EVALUATED` |
| `InvocationStatus` | `COMPLETED`, `FAILED`, `TIMED_OUT`, `UNSUPPORTED`, `NOT_RUN`, `MISSING_RESULT` |
| `ProviderFailureReason` | `UNAVAILABLE`, `TIMEOUT`, `INVALID_RESPONSE`, `UNSUPPORTED_CAPABILITY`, `NOT_REQUESTED`, `MISSING_RESULT`, `INTERNAL_ERROR` |

The prediction origin values belong to
[policy](../../../policy/architecture.md).

## Invariants

- **One attempt, one row.** A pair of a completion-eligible manifest and a
  candidate revision produces exactly one job record.
- **A missing answer is recorded as missing.** A non-`SUCCEEDED` outcome carries
  at least one reason code; `NOT_EVALUATED` carries why and no job id.
- **An unreached question stays unevaluated.** A non-completed invocation forces
  capability, policy effect, and authorization to `NOT_EVALUATED`, and `PASS` or
  `FAIL` then requires a completed one.
- **The origin cannot be substituted.** A model-backed requirement is met only
  by a model-backed prediction, or by a hybrid whose responsibility map names
  that responsibility as model-owned.
- **The trace is append-only.** Sequence numbers increase, simulation time never
  goes backwards, identity never changes, an actuator command reference is
  paired with its result, and an appended record either enters the trace whole
  or leaves the stream unchanged.
- **Digests are canonical.** Serialization rejects unknown fields and non-finite
  numbers, and the same record always produces the same digest.
- **No held-back content.** No record carries a raw image, credential, prompt,
  or hidden reasoning; it carries digests, revisions, references, metrics, and
  reason codes.
- **No record decides eligibility.** The counted job attempts come from the job
  specification through
  [qualification](../qualification/data-models.md#counted-job-attempt); a job
  record cannot add, remove, or relabel one.
