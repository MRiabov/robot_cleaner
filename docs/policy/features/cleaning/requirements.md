# Cleaning requirements

## Outcome

One pane and its frame are cleaned by a repeatable pass that stays inside them,
holds brush contact, and ends in a recorded outcome with pane coverage. At P0
the pass is dry; water and rinse are P2. The machine reaches that outcome
without a person confirming the target, the alignment, or the pass.

## Requirements

| ID | Requirement |
| --- | --- |
| [CLN-005](../../../prd.md#cleaning) | The robot executes a repeatable pass over a rectangular pane chosen by the policy and accepted by safety and stability, with no routine human confirmation. |
| [ARM-010](../../../prd.md#mast-and-reach) | The robot finds the pane edges and generates the mounted cleaning motion inside the validated operating domain. A model-backed policy proposal may choose or refine the target and never streams the motion. |
| [ARM-012](../../../prd.md#mast-and-reach) | Accepted mast motion shows yaw, elevation, and extension progressing over simulation time under bounded control, with stop and fault behaviour. |
| [CLN-006](../../../prd.md#cleaning) | The robot supports rinse only, scrub and rinse, and an extra-dirty pass. |
| [CLN-007](../../../prd.md#cleaning) | The robot estimates water use per job and warns when the water cannot cover the next pass. |
| [CLN-008](../../../prd.md#cleaning) | The robot detects remaining dirt or streaking and may request one bounded extra-clean region per pane, with at most two extra passes. |
| [CLN-009](../../../prd.md#cleaning) | The pass aims for the sill. The lowest `0.25 m` is best-effort: rinse water running down the glass cleans it, so a pose that cannot reach it still completes the pane. |
| [CLN-001](../../../prd.md#cleaning), [CLN-002](../../../prd.md#cleaning) | Purified water reaches the head from the vehicle supply when available, and the onboard tank covers limited work where the hose cannot. |

The executor must hold:

1. Pane-local coordinates in metres, origin at the lower-left corner, `+x` right
   and `+y` up when looking at the exterior face.
2. A pane-coverage path inside the pane, with the engaged brush swath clipped at
   the edge, and a configured minimum pane coverage ratio checked before the
   pass starts. The swath is the engaged width the brush actually touches —
   `2√(2Rδ)` at the compression the pass holds — not the carrier's nominal
   size. The plan uses `0.005 m` as its design compression
   ([ADR 03](ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)).
3. Every pose inside the current stability envelope, and water enabled only
   while the workflow state is `CLEANING` and the assessment is current.
4. Pause, abort, and e-stop that stop the motion and disable the water, and a
   resume that reauthorizes water before the next pass.
5. A result per pane: pane id, pane coverage, completed passes, whether the edge
   and rinse path ran, and the water outcome.
6. For [CLN-008](../../../prd.md#cleaning): one axis-aligned region wholly
   inside the cleanable pane, at most 25% of its area, one active at a time, at
   most two extra passes for the same region, with the interruption point and
   the scrub pattern chosen by software.
7. For [CLN-009](../../../prd.md#cleaning): the pane-coverage path aims for the
   sill and stops where the pose allows. The lowest `0.25 m` may be left, is
   recorded, and is not a failure.
8. Contact is bounded by the closest clearance between the rigid carrier and the
   estimated pane surface, never by a bristle-deflection reading, and the bound
   is never closer than `minimum_carrier_clearance_m`. The engaged tufts locate
   the contact and do not drive the press; pane coverage is credited from the
   carrier's pose and the gap it held. The brush is pressed into the pane before
   the stroke starts and held there through it: the preload is the cleaning
   contact and the reaction the stance carries, so the pass does not rely on
   intermittent touch
   ([ADR 13](ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)).
   The result names the contact channel and the pane surface origin
   ([ADR 06](ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
9. A stroke is credited only when five predicates hold, each read from the run's
   own `WindowWaypointResult` list
   ([data models](data-models.md#strokepredicate)): **carried** — every accepted
   waypoint held a carrier gap inside the accepted compression range on the
   plane the stroke meets and reported an engaged tip; a frame member swept
   by the side of the bed is carried by the engaged side and the effort
   residual, with the gap held over the glass beside it; **continuous** — no
   waypoint between the first and
   the last was refused; **on plan** — every accepted waypoint's swept footprint
   stayed inside the stroke's planned corridor, reported as the distance from
   the planned footprint rather than as a gate on a single point
   ([ADR 12](ADR.md#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it));
   **seated** — every accepted waypoint
   carries a contact load on the effort residual and the head has settled;
   **complete** — the last waypoint was accepted. A partial stroke is a partial
   result, reported as such.
10. Pane coverage is credited per stroke from the carrier's pose and the gap it
    held: consecutive accepted waypoints of one stroke are joined, the swath is
    the engaged width at the held compression, the credit is clipped to the
    planned stroke's footprint, and an isolated waypoint credits nothing.
    Any part of the brush that lands on the target counts: a brush cleans
    wherever it lands, not only under its centre. A frame member is credited per
    pass at the height that pass covers: the brush footprint that landed over
    the member is clipped to the member's rectangle, the passes are united, and
    the region's credited area is that union. A member swept by the side of the
    bed credits the side's overlap rather than the engaged width at its centre
    line, and a pass that covers only part of the member credits only that
    part. The depth map's layers say which layer the footprint is on at each
    height, so the member's layer and the glass layer are credited apart.
11. A waypoint the mast cannot hold — outside the joint travel, the stroke
    envelope, or the mechanism, or closer than the carrier bound allows — is
    recorded as refused and the stroke continues. Each waypoint's pose is
    solved from the previous waypoint's pose, never re-seeded globally.
12. The contact channel is the joint effort residual against a free-space
    baseline taken at the same waypoint before the stroke presses. The result
    records the residual per waypoint.
13. The plan sweeps every derived frame region, not only the glass and the top
    pass
    ([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).
    `build_window_target` derives one region per window-owned `WINDOW_FRAME`
    scene box — every plastic member on the glass — and the top rail is swept by
    the top pass. Every region carries its own `proud_of_glass_m`, and every
    region above the reachable floor is required: one the working position
    cannot seat on fails the plan with `FRAME_REGION_UNREACHABLE` rather than
    being dropped. A region below the reachable floor is best-effort, as
    requirement 7 records the lowest `0.25 m`. The lintel, the reveal, and the
    projecting sill are not plastic members and are not regions; the sill is
    recorded best-effort the same way.
14. No stroke touches a wall return; a touch is a failure. A reveal or a
    lintel is an `ELEVATION_WALL` box standing in front of the frame, and
    neither the head's rigid box nor its bristle bed may touch it
    ([ADR 10](ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
    The plan keeps the head and the bed clear on each lane's cross axis and
    shortens the stroke where a return crosses its long axis; a plastic member
    beside a return is swept by the side of the brush, with the lane moved
    inboard until the head clears and the bed's side still over the member, and
    is not dropped. At run time the executor measures the head and the bed
    against every return each tick and fails the stroke with a recorded
    wall-return contact; a waypoint that would enter one is not driven. It also
    reads the mast guardrail report: a guard hold on an axis the step needed
    stops the stroke and re-observes, and the clamp is recorded, so a prevented
    contact is not read as a settled waypoint. When the report says the measured
    pose is already inside a clearance, the executor commands the escape before
    it re-observes.
15. A cleaning pass runs downward or side to side; an upward move is a
    non-cleaning return and is not credited. A down pass may be followed by an
    up return on the same line. The current upward pane coverage bands are a
    recorded mechanism workaround — the extension axis cannot retract under load
    — and are not the rule; the gap is tracked in the development context.
16. A pass is judged on the area it covered, not on the waypoint line
    ([ADR 12](ADR.md#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it)).
    The waypoint grid is the discretisation of a planned region; the credit is
    the union of the footprints the pass laid on the target, and a footprint
    that leaves the target loses only the part that left.
17. The press holds a preload above the head's measured wobble and below the
    carrier bound, and a pass that loses it fails. The wobble amplitude and the
    restitution of the mast and the bristles are measured, not assumed
    ([ADR 13](ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)).

The pass is planned only for a window face the policy's
[window face workability predicate](../../architecture.md#the-workable-window-face-decision)
returned `WORKABLE`, and only over that result's required regions. A rule-named
best-effort region the chosen position cannot reach is recorded and does not
fail the pass, as `CLN-009` does for the lowest `0.25 m`; an unnamed required
region the plan cannot cover is a planning failure, not a path to clip.

## Acceptance

### A rectangular pane and its frame complete inside their bounds

- Given a pane with known width and height, its plastic frame — top rail,
  bottom rail, stiles, and any mullion or transom — and an assessment that
  allows the cleaning-start pose.
- When the workflow stabilizes, aligns, runs the dry mechanism pass over the
  glass and the frame, and retracts.
- Then every path point is inside the pane or the frame region it belongs to,
  the pane coverage ratio meets the minimum, every frame region above the
  reachable floor has a credited stroke, `frame_pass_complete` is true, and the
  result names the pane, its pane coverage, and the completed passes. Every
  point credited to pane coverage came from a carrier held inside the accepted
  gap range, and the result reports the engaged width it swept.
- And the projecting sill is recorded best-effort whether or not it ran, and it
  does not make the pass fail.

Water and rinse are not modelled at P0 and are not part of this case; the P0
pass is dry.

### The carrier bounds the approach and the contact origin is named

- Given a pane surface, a mast that deflects under load, and an approach that
  would otherwise press past the accepted compression range.
- When the executor runs a pass.
- Then the press stops on the carrier's clearance to the estimated pane surface,
  the compression stays inside `0.002` to `0.020 m`, the carrier never comes
  closer than `minimum_carrier_clearance_m`, and the result names the contact
  channel and the pane surface origin.

### A refused assessment stops motion, and a resume reauthorizes water

- Given a workflow that is aligning or cleaning, and an assessment that is
  denied, stale, future-dated, or outside the envelope.
- When a mast actuator command is due, and again when the field technician
  resumes the paused workflow.
- Then no actuator command reaches the adapter, water is disabled, the fault
  names the supplied reason, and a resume enables water only through
  `ENABLING_WATER` after the assessment passes.

### Contact loss, force, and e-stop reach named outcomes

- Given a pass with water on.
- When contact is lost, water runs low, a force transient exceeds the limit, an
  actuator limit is reached, or an e-stop occurs.
- Then contact loss and low water pause for a field technician, the force
  transient and the actuator limit enter fault lockout, the e-stop preempts
  everything, and each outcome is recorded with its simulation time.

### A path outside the pane is refused

- Given a planner configuration whose passes do not stay inside the cleanable
  area, or whose pane coverage falls below the minimum.
- When the plan is produced.
- Then planning fails with a reason and no pass is attempted. The executor does
  not clip the path silently or lower the minimum to make it pass.

### The fixed-rule pass generalizes across window faces

- Given one window with at least three window faces — a front and two cheeks at
  `45` degrees — and one working position per window face.
- When the fixed-rule policy plans and runs each window face's pass from its own
  working position.
- Then each window face completes inside the same contact and pane coverage
  bounds, the plan adapts reach, clearance, and strokes to the window face, and
  no constant is tuned to one window face.
- And the owner's sign-off follows those runs; a single window face is never
  presented for acceptance.

### An abnormal-soiling region is bounded

- Given a finished pass and a model-backed request for one more clean.
- When the region is outside the pane, larger than 25% of it, a second region
  while one is active, or a third pass on the same region.
- Then the request is refused with a reason and the pane is not marked complete
  on the strength of it. A valid request runs at a safe interruption point and
  stops after its repeat count.

## Out of scope

- Stability, wind, support, and the safe-to-clean authorization. The runtime
  owns the authorization; the policy's window face workability predicate owns
  whether a feasible position exists.
- Pane detection and target selection. Perception and the oracle-backed
  reference own them.
- Real dirt removal, streak-free glass, and cleaning-fluid behaviour. P0 records
  pane coverage and the decision, not cleaning quality.
- Water, rinse, and the fluid path. The P0 pass is dry; the water requirements
  (`CLN-001`, `CLN-002`, `CLN-006`, `CLN-007`) are P2.
- Firmware, physical brush dynamics, and sim-to-real transfer, which are P2.
- The job order and the window statuses. Window order owns them.
- A second working position on one window face. P0 cleans each window face from
  a single position; a window face that position cannot reach in full is a P1
  case. A window with several window faces, such as a canted bay, is in scope,
  because each window face is a complete static pass and the reposition between
  window faces is the same act as the move between windows.
