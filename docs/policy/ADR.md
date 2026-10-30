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

2026-07-18

## Open questions

- Are the five task types of
  [01](#01-prediction-requests-share-one-envelope-and-one-typed-task) right, or
  should a task carry a capability list instead? No real-model probe has run
  against a model provider yet.
- Should a request bound the size of a detached input, so a model provider is
  never handed media it will refuse?
- [01](#01-prediction-requests-share-one-envelope-and-one-typed-task) holds the
  envelope, the five task types, the input-slot statuses, and the digest rule.
  Which of those is the decision, and which are consequences that belong in a
  data model?
