# Policy decisions

Numbered decisions owned by the policy epic. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 0010. Model-provider requests share one header and carry a typed task

**One provider-neutral `ModelRequest` identifies the source state revisions,
simulation-time validity, input slots, task, and allowed output; a separate
`ModelInvocation` records one execution of it.** The task is a discriminated
union: `perception_2d`, `spatial_3d`, `slow_reasoning`, `fast_navigation`,
`fast_alignment_cleaning`. Each input slot is `AVAILABLE` with a digest, source
revision, capture time, frame, and calibration, or states `MISSING`,
`OCCLUDED`, `UNSUPPORTED`, or `STALE`; its bytes travel as a detached
attachment, never in the persisted record. Both digests are SHA-256 over
canonical JSON, excluding their own id. No response authorizes its own
execution, and oracle truth never enters a request.

Why: an oracle, a baseline, a replay, and several model providers can be
compared on one request digest, while each sees only its task's inputs.

Rejected: one flattened request carrying all policy state; a separate request
shape per model provider.

2026-07-18
