# Cleaning decisions

Numbered decisions owned by the cleaning feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. The mounted-cleaning executor, not the policy, owns mast motion

**Decided:** once the runtime accepts a pane target and enters `MAST_OPERATION`,
the mounted-cleaning executor generates every actuator reference. It owns
alignment, approach, contact, force limits, pane coverage, water, interruption,
back-off, and retraction. The policy may propose pane geometry, target
refinement, obstruction, contact, visibility, and completion estimates, and may
request stop, re-observe, skip, review, or extra cleaning of one pane-local box
covering at most 25% of the cleanable region, repeated once or twice. No policy
proposal carries a mast trajectory, and a model provider that stops answering
leaves no motion or water running.

**Why:** pane coverage is a geometric problem with a direct solution, and
cleaning must not depend on a model provider's latency or availability.

**Rejected:** learned cleaning trajectories; human-confirmed passes, which break
passive supervision.

2026-07-18
