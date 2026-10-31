# Job records requirements

## Outcome

Every job attempt leaves exactly one job record and one replayable episode
trace, and every model-backed decision leaves one experiment result record that
states what was measured, what was not, and what it changed. Nothing is inferred
from a gap.

## Requirements

| Requirement | Rule | Source |
| --- | --- | --- |
| One row per attempt | A completion-eligible manifest and candidate revision pair produces exactly one job record. An external retry is not part of the attempt. | [`AUT-009`](../../../prd.md#autonomy) |
| Counting fixed before the run | The job record carries whether the attempt counts, and that answer is derived from the job specification before any policy result is seen. | [`ENV-004`](../../../prd.md#p0-scene-policy-qualification) |
| No silent success | A missing result, timeout, crash, lost prediction origin, intervention that changed the outcome, and safe autonomous-incomplete ending are each recorded as a failure. Absence is never a pass. | [`AUT-009`](../../../prd.md#autonomy) |
| The attempt is replayable | The episode trace is append-only, hash-chained, and replays to its recorded digests. A trace that cannot be replayed is a defect, not a tolerance. | [`ENV-008`](../../../prd.md#p0-scene-policy-qualification) |
| Three readers stay apart | The policy reads its policy observation record, training reads training pairs, and the evaluator reads the job specification and outcomes. No type or serializer lets the policy acquire a held-back field. | [`AUT-009`](../../../prd.md#autonomy) |
| The answers stay separate | The experiment result record answers invocation, quality, policy effect, authorization, and job outcome independently, and keeps "not evaluated" where the attempt never got there. | [`AUT-009`](../../../prd.md#autonomy) |
| The origin is never laundered | A model-backed claim is supported only by a model-backed prediction or by a hybrid that keeps that responsibility model-owned. Oracle truth never satisfies it. | [`AUT-009`](../../../prd.md#autonomy) |
| A stored result is stably serialized | The same stored result serializes to the same bytes and the same digest, rejects non-finite numbers and unknown fields, and carries no raw image, credential, prompt, or hidden reasoning. | [`ENV-008`](../../../prd.md#p0-scene-policy-qualification) |
| Safety is observable | A critical safety or property event is recorded with a structured fault or reason code and the measurement behind it, so the rate and its safety claim are read from the same job record. | [`AUT-010`](../../../prd.md#autonomy) |

## Acceptance

### One attempt, one outcome, one trace

- **Given** an attempt in which the policy chose a target and the runtime
  refused the resulting actuator command at the job site edge,
- **when** the stored results are produced,
- **then** one job record reports an incomplete outcome with the refusal reason,
  its counted flag comes from the job specification, and the episode trace
  replays to the recorded digests.

### A model-backed claim is refused an oracle-truth answer

- **Given** an invocation whose prediction origin is oracle truth and a
  capability assessment that declares a model-backed responsibility,
- **when** the experiment result record is validated,
- **then** validation refuses the experiment result record with a stable
  origin-mismatch reason instead of reading oracle truth as a model-backed
  result.

### A missing result is recorded, not omitted

- **Given** a completion-eligible manifest with no recorded outcome after its
  attempt window closes,
- **when** the attempt set is assembled,
- **then** exactly one job record reports a failure for it, and the missing
  result is not replaced by a later run.

### A modified trace is refused

- **Given** a trace entry that was edited, reordered, or truncated after it was
  appended,
- **when** it is replayed,
- **then** the episode replay refuses the trace with a stable reason and no
  job record from it is reported as a result.

## Out of scope

- Deciding what job completion means for a scene: the job specification owns it.
- Deciding which attempts count, and the policy qualification suite they belong
  to: [policy qualification](../policy-qualification/README.md) owns the policy
  qualification suite and the counted job attempts.
- Running the attempt, accepting an actuator command, or judging stability: the
  runtime owns those.
- The policy qualification report and the one-run rule.
- Production access control, encryption, retention, and remote storage for the
  stored-data roots.
