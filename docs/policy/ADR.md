# Policy decisions

Numbered decisions owned by the policy epic. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 01. Model-provider requests share one envelope and one typed task

**Decided:** one provider-neutral `ModelRequest` is the request envelope. It
records the revision of every input it reads, the simulation interval in which
it is valid, its input slots, its task, and the output it may return. A
separate `ModelInvocation` records one execution of a request. The task is one
of five named types: `perception_2d`, `spatial_3d`, `slow_reasoning`,
`fast_navigation`, `fast_alignment_cleaning`. An input slot is `AVAILABLE`,
with a digest, source revision, capture time, frame, and calibration, or it
says why it is not: `MISSING`, `OCCLUDED`, `UNSUPPORTED`, or `STALE`. Slot
bytes travel as a detached attachment and never enter the stored record.
`request_digest` and `invocation_digest` are SHA-256 over canonical JSON, and
each excludes its own id. No response authorizes its own execution, and oracle
truth never enters a request.

**Why:** an oracle reference policy, a rule-based baseline, an episode replay,
and several model providers can then be scored against one request digest,
while each sees only the inputs its own task allows.

**Rejected:** one flattened request carrying every policy record; a separate
request shape per model provider.

2026-07-18
