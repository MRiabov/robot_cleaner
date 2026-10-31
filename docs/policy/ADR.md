# Policy decisions

Numbered decisions owned by the policy epic. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 01. Prediction requests share one envelope and one typed task

**Decided:** one `PredictionRequest` is the envelope for the question the policy
asks. It is neutral about which prediction origin answers: a model-backed
policy, an oracle reference policy, a rule-based baseline, an episode replay, or
a stub. It records the revision of every input it reads, the simulation interval
in which its answer is valid, its input slots, its task, and the forms its
prediction may take. A separate `PredictionInvocation` records one attempt to
answer a request by one origin. The task is one of five named types:
`perception_2d`, `spatial_3d`, `slow_reasoning`, `fast_navigation`,
`fast_alignment_cleaning`. An input slot is `AVAILABLE`, with a digest, source
revision, capture time, frame, and calibration, or it says why it is not:
`MISSING`, `OCCLUDED`, `UNSUPPORTED`, or `STALE`. Slot bytes travel as a
detached attachment and never enter the stored record. `request_digest` and
`invocation_digest` are SHA-256 over canonical JSON, and each excludes its own
id. No prediction authorizes its own execution, and oracle truth never enters a
request.

**Why:** the same question can be put to an oracle reference policy, a
rule-based baseline, an episode replay, and several model-backed policies, and
all of them can then be scored against one request digest. Each sees only the
inputs its own task allows, and the experiment record still says which origin
answered.

**Rejected:** one flattened request carrying every policy record; a separate
request shape per prediction origin.

Superseded in part 2026-10-31 by
[02](#02-a-request-names-a-capability-not-a-task): the five task types are
replaced by the capability list.

2026-07-18

### 02. A request names a capability, not a task

**Decided:** a `PredictionRequest` names one capability from
[the capability list](perception.md#what-each-responsibility-must-report). The
capability says what the policy is asking about, and it is not a model selector:
one origin may answer several capabilities, and the invocation records which
origin answered. The capability shapes the input slots a request may expose and
the output forms it may return, and it fixes nothing else.

**Why:** the five former task types mixed modality (`perception_2d`), space
(`spatial_3d`), rate (`slow_`, `fast_`), and job responsibility
(`fast_alignment_cleaning`), and three required responsibilities — wind, brush
contact, and hose and water — fitted none of them. A list of capabilities taken
from the rows of [perception](perception.md) can grow without widening a rate
bucket, and one model can answer several of them without the request changing
shape.

**Rejected:** growing the flat list to eight types, which keeps four axes in one
field; declaring wind, brush contact, and hose and water non-model-backed, which
contradicts [perception](perception.md) without a measurement.

2026-10-31

### 03. One fine-tuned model answers every capability

**Decided:** the policy has one model-backed origin. It is a robotics model
fine-tuned on the generated episode data, and it answers every capability the
policy asks for. A second model, a separate detector, or a hand-built pipeline
is added only when a measured failure on the development or validation sets
cannot be repaired by more data, better labels, or another fine-tuning run, and
the addition is recorded here before it is built. No separate model is a
precondition for any tier: every tier is measured with the one model, and a
second model is an optional lever that must beat it on the measured rate before
it is kept. Every capability still records which origin answered it, so a run
shows whether the single model carried it or a fallback did.

**Why:** a general model improves with data and compute, while a hand-written
decomposition fixes the answer where it was written. Splitting the policy into
per-capability models is therefore a cost paid before any measurement, and it
hides the question this work is about: whether one fine-tuned model can carry
the cleaning decision. The single model's failure stays visible rather than
absorbed, because the attempt record names the origin behind every capability.
Stacking retrieval, tools, and per-capability models around one model is also
the pattern a simpler agent on the same model has repeatedly beaten, so a
harness is a means added after a measurement, never a stage on the way.

**Rejected:** one model per capability from the start; a fixed detector plus a
planner plus a completion classifier, which is the deterministic baseline the
model is meant to beat.

2026-10-31

## Open questions

- Should a request bound the size of a detached input, so a model provider is
  never handed media it will refuse?
- [01](#01-prediction-requests-share-one-envelope-and-one-typed-task) and
  [02](#02-a-request-names-a-capability-not-a-task) hold the envelope, the
  capability list, the input-slot statuses, and the digest rule. Which of those
  is the decision, and which are consequences that belong in a data model?

## Resolved questions

- Are the five task types of
  [01](#01-prediction-requests-share-one-envelope-and-one-typed-task) right, or
  should a task carry a capability list instead? No real-model probe has run
  against a model provider yet.
  *Answered (agent default, 2026-10-31, not owner-verified):* a request names a
  capability from
  [perception](perception.md#what-each-responsibility-must-report), and the five
  types are replaced by
  [02](#02-a-request-names-a-capability-not-a-task).
