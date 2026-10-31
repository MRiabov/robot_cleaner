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
detached attachment and never enter the stored prediction request.
`request_digest` and `invocation_digest` are SHA-256 over canonical JSON, and
each excludes its own id. No prediction authorizes its own execution, and oracle
truth never enters a request.

**Why:** the same question can be put to an oracle reference policy, a
rule-based baseline, an episode replay, and several model-backed policies, and
all of them can then be scored against one request digest. Each sees only the
inputs its own task allows, and the experiment result record still says which
origin answered.

**Rejected:** one flattened request carrying every policy observation record; a
separate request shape per prediction origin.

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

### 03. The policy is a composition of task models

**Decided:** the policy's output is one, but the policy is a composition, not a
single model. It has three roles: a slow decision model that decides whether and
which window to clean, a fast execution model that drives, approaches, and
places the mast to clear an obstruction, and task-specific safety models where a
task needs one, such as wind or support and slip. Deterministic layers own the
safety envelope, the cleaning sweep, and the coverage and completion accounting;
a task that has a deterministic answer does not get a model.

P0 starts with the two required roles and no separate safety model: the
deterministic envelope covers wind, support, and slip until a measured case
shows it cannot. A task safety model is added only then, and only for that
task.

Within a role, one model is the starting composition, and a second model in that
role is added only after a measured failure on the development or validation
sets cannot be repaired by more data, better labels, or another fine-tuning run,
with the addition recorded here before it is built. Across roles, the slow and
fast models are different tasks with different timescales and data, and a wind
model is not a driving model. Every capability records which origin answered it,
so a run shows which model carried which part.

**Why:** the decision and the execution have different requirements. The slow
model reasons over the job and tolerates latency; the fast model closes a
driving and clearance loop and cannot. A single generic model would compromise
both, while one model per perception capability is a cost paid before any
measurement. A task safety model is a task in its own right, not a second copy
of the driving model. The composition is the cheapest hypothesis that can reach
a tier, not a checklist: a model is added when a measured failure shows that the
deterministic envelope or the existing model cannot hold the tier.

**Rejected:** one fine-tuned model for every task; one model per perception
capability from the start; a fixed detector plus a planner plus a completion
classifier as the product, which is the deterministic baseline the models are
meant to beat.

2026-10-31

## Open questions

- Is the fast execution model's output a bounded motion or goal that the
  skid-steer controller maps to wheel speeds, or per-wheel velocities? The
  former keeps the drive controller deterministic and the action space small;
  the latter gives finer control at the cost of a much larger action space and a
  harder safety envelope.
- Does a learned cleaning task model ever beat the deterministic sweep? The
  sweep is the baseline until a measured comparison shows a model adds coverage
  or quality the sweep cannot reach.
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
