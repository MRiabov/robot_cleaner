# Cleaning decisions

Numbered decisions owned by the cleaning feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. The mounted-cleaning executor, not the policy, owns mast motion

**Decided:** once the runtime accepts a pane target and enters `MAST_OPERATION`,
the mounted-cleaning executor generates every actuator reference. It owns
alignment, approach, contact, force limits, pane coverage, water, interruption,
back-off, and retraction. The policy may propose pane geometry and a refined
target, report an obstruction or contact, estimate visibility and pane
completion, and request stop, re-observe, skip, review, or extra cleaning of one
box inside a pane covering at most 25% of its cleanable region, at most twice.
No policy proposal carries a mast trajectory, and a model provider that stops
answering leaves no motion or water running.

**Why:** pane coverage is a geometric problem with a direct solution, and
cleaning must not depend on a model provider's latency or availability. The
paper makes the same point: large weights do not need to direct every brush
stroke.

**Rejected:** learned cleaning trajectories; human-confirmed passes, which break
passive supervision.

2026-07-18

### 02. Water is enabled only inside an authorized cleaning pass

**Decided:** water is enabled after the head is aligned and while the workflow
state is `CLEANING`, the physical mode is `MAST_OPERATION`, the stability
assessment is current and allows the pose, and the supply is available. Water is
disabled before retraction. Pause, abort, contact loss, a force transient, low
water, an actuator limit, and an e-stop all disable it, and a resume takes the
workflow back through `ENABLING_WATER` rather than restoring the previous valve
setting.

**Why:** water on a head that is not against the glass wets the wall, the
mounting, and the ground, and it drains the supply the job depends on. A resume
that restored the valve would re-open water on a machine whose condition changed
while it was paused.

**Rejected:** leaving water on between passes to avoid valve cycling; treating a
resume as a continuation of the interrupted pass.

2026-10-30

### 03. The executor measures the engaged tips, not the brush centre

**Decided:** the position the executor corrects toward a waypoint, and the
points it credits to pane coverage, are the centroid of the tufts carrying
compression. A waypoint is aimed at the planned pane point offset by the design
compression along the pane normal, and a run reports the engaged tuft count and
the engaged band beside the compression. The carrier's nominal footprint never
stands in for the engaged set.

**Why:** the brush is a convex bed
([hardware ADR 12](../../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)),
so the mean of every tip sits `2R/π ≈ 0.081 m` behind the tangent point on a
half-wrapped bed. A correction taken on that mean reads a deliberate `0.010 m`
press as a `0.071 m` miss and walks the head into the glass; the earlier run,
with the flat face aimed at the pane, reached `0.244 m` of measured compression
before it was stopped. Pane coverage credited from unengaged tips claims a swath
that never touched, and a `0.38` by `0.12 m` carrier dimension is not a contact.

**Rejected:** correcting on the mean tip with a calibrated offset, which hides
the bed geometry in a constant that changes with wear and elevation; crediting
the nominal footprint.

2026-11-01

## Open questions

- [02](#02-water-is-enabled-only-inside-an-authorized-cleaning-pass) leaves a
  field technician unable to rinse by hand, while `OPR-002` promises a manual
  cleaning start and stop. Does manual water return, and in which workflow
  state?
- `CLN-008` bounds one re-clean request by two numbers: the box may cover at
  most `25 %` of the cleanable pane, and the same region gets at most two extra
  passes. Is area the right bound at all, or is the repeat count alone enough?
  If area stays, should `25 %` be derived from brush width and water budget
  rather than stated?
- Is the window frame, including the top pass the planner withholds when the
  pose cannot reach it, part of P0 cleaning, or is pane completion glass-only?
  It changes
  [03](#03-the-executor-measures-the-engaged-tips-not-the-brush-centre) and the
  pane-coverage requirement.
- Does the P0 cleaning acceptance run the water and rinse path, or is the dry
  whole-window mechanism pass a separate case? It changes the acceptance case in
  [testing](testing.md) and the executor's water handling.
- Is pane coverage measured with the swath at the design compression (`0.010 m`)
  or at the compression the pass actually holds? The pass has exceeded the
  design compression, and the answer changes
  [03](#03-the-executor-measures-the-engaged-tips-not-the-brush-centre) and the
  reported swath.
