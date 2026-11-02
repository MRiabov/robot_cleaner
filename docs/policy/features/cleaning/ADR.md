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
the engaged width beside the compression. The carrier's nominal footprint never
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

**Amended (2026-11-02):** pane coverage is credited from the
**carrier's pose and the gap it held**, using the engaged width the bed's
curvature gives at that gap. The centroid of the engaged tufts is retired as the
credit basis: it is a simulator quantity with no hardware counterpart, so a
result scored on it cannot be reproduced on the machine. The rejection above
still stands — the carrier's nominal rectangle is not a contact.

2026-11-01

### 04. The water path orders the working positions

**Decided:** the plan is top-first over the cleanable regions, not over the
working positions. Within a region the strokes run top to bottom; the top frame
and lintel are cleaned before the glass, and the sill and runoff strip last.
Across working positions the order is a topological order of that precedence: a
region above another that shares its water path runs first, while side-by-side
columns that do not share a water path are unordered and the support-cycle and
travel cost decides their order. A working position that covers an upper pane
coverage band therefore precedes one that covers a lower overlapping pane
coverage band, whatever its index is.

**Why:** the rinse water runs down, so glass cleaned before the region above it
is re-wetted and streaked. `TopFirstWindowPlanner` already runs top-first for a
single position; a wide window with several working positions breaks that rule
if the position loop runs before the water precedence. The field technician's
practice is the same: start at the top and let the water work down. The
precedence is over regions because the working positions are columns, not rows;
re-starting at the top of every column is not the same rule.

**Rejected:** re-running top-first from the top of every working position, which
still allows an upper column to run after a lower one; a fixed left-to-right or
nearest-first order that ignores the water path; treating the working-position
index as the cleaning order.

**Consequence:** the plan publishes the region precedence and the
working-position sequence, and the number of working positions is derived from
the cover and priced by the support-cycle cost
([navigation ADR 04](../navigation/ADR.md#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)).

2026-11-01

### 05. The region partition is a policy decision; job completion is the whole window

**Decided:** the policy decides how a window is segregated into cleanable
regions — by terrain, reach, and the members in front of the glass. The
partition never changes what "complete" means: a window is complete when the
job specification's required panes are cleaned, and a region the policy leaves
best-effort is recorded, as the runoff strip is.

**Why:** the same window needs different regions on level ground and on a slope,
at different stand-offs, and around a sill or a hedge; that is a decision the
policy makes from its policy observation and its mechanism. Job completion is a
product rule, not a planning output, so it stays fixed.

**Rejected:** deriving job completion from the region set, which would let a
policy pass by defining small regions; a fixed region grid that cannot follow
terrain and reach.

**Consequence:** the required and best-effort split comes from
[the workable window face decision](../../architecture.md#the-workable-window-face-decision).
A window face whose required regions need a second working position is not
attempted at P0; it is skipped with `SECOND_POSITION_REQUIRED`, not partially
cleaned.

2026-11-01

### 06. The contact bound is the carrier's clearance, not the bristle's compression

**Decided:** the executor's contact detection and its hard stop are the closest
clearance between the rigid carrier and the estimated pane surface. The carrier
position comes from the commanded and measured joint positions and the mast
mechanism description, and the bound is the declared
`minimum_carrier_clearance_m` with the design compression at the middle of the
accepted compression range. The engaged-tuft set localises contact and never
drives the press; pane coverage is credited from the carrier's pose and the gap
it held ([03](#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)).
A result names the origin of its contact channel and the origin of the pane
surface it was bounded against.

**Why:** bristle compression is not a measurable quantity on this machine
([hardware mechanism](../../../hardware/mechanism.md#cleaning-head)).
No candidate sensor observes the head's true pose, and a sensor placed at the
head reports mast bending, joint play, head compliance, and bristle deflection
together, so no measurement separates the bristles from the chain that carries
them. A `0.002 m` threshold on that sum is a control input the machine will
never produce.

The carrier is rigid, and the tips stand `0.0762 m` radially off it
([hardware ADR 12](../../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)):

| Carrier gap | Compression | Meaning |
| --- | --- | --- |
| `0.0762 m` | `0.000 m` | first bristle contact |
| `0.0742 m` | `0.002 m` | bottom of the accepted compression range |
| `0.0662 m` | `0.010 m` | design |
| `0.0562 m` | `0.020 m` | top of the accepted compression range |
| `0.002 m` | bottomed out | hard bound, the plastic must never reach the glass |

**Amended (2026-11-02):** that table is the square presentation. The tips stand
radially off the carrier, so at a presentation angle `theta` between the bed's
face and the pane normal the tangent point moves `theta` round the arc and every
gap above scales by `cos theta`: first contact is `0.0762 cos theta`, and the
carrier gap that holds a compression `c` is `(0.0762 - c) cos theta`. The mast
has no wrist, and the quarter cylinder is what keeps tufts on the glass across
the working elevation band
([hardware mechanism](../../../hardware/mechanism.md#cleaning-head)), so the
executor measures `theta` from the carrier's pose at each waypoint, clamps it to
the bed's half arc, and derives its press gap that way. At the seed `801` stile
the measured presentation runs `35` to `58` degrees, which puts first contact
between `0.040` and `0.062 m`; the flat-face table would have pressed about
`25 mm` short of contact at the lower waypoints and reported no contact at all.

So the approach is a tolerance problem, not a measurement problem: an `18 mm`
operating window below first contact, and `64 mm` of slack between the design
point and the hard bound. That budget is spent on the two estimates the approach
actually needs — the pane surface and the mast deflection — instead of on a
sensor that
cannot exist.

**Rejected:** tuft slide displacement as the control channel, which is a
simulator definition with no hardware counterpart; a head-mounted sensor as the
primary contact channel, because it cannot separate bristle deflection from the
rest of the chain; correcting on the mean tip with a calibrated offset, which
[03](#03-the-executor-measures-the-engaged-tips-not-the-brush-centre) already
rejects.

**Consequence:** the window is not one pane plane. It is a family of
near-parallel surfaces at different depths along one shared normal: the glass,
the frame and its members standing proud of it, an openable sash at a third
depth, and a sill lying across the bottom of the stroke rather than parallel to
the glass. So the bound uses the offset of the region the stroke contacts, which
the plan already carries, and not a single plane.

The channels are then named rather than implied:

| Channel | Source |
| --- | --- |
| Tool pose | the head camera on the mount ([hardware mechanism](../../../hardware/mechanism.md#brush-pose)), or the kinematics when it is unavailable |
| Pane surface normal and reference depth | the declared window at P0, the depth and normal channels at P1 |
| Region offset | the plan's `contact_region`, not perception |
| Contact | the effort residual against a free-space baseline |
| Pane coverage credit | the carrier's pose and the gap it held, oracle truth at P0 ([03](#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)) |

The bound is therefore only as good as the normal estimate plus the deflection
estimate, and both are reported with the result rather than folded into the
press. A bound against a declared pane surface is not a measurement of contact
and is never reported as one.

Two of those channels do not exist yet. The runtime state snapshot carries no
joint effort, so the effort residual cannot be computed, and there is no
free-space baseline to compute it against. Until both land, contact is bounded
against a commanded gap rather than an achieved one, and a result says so.

An openable sash is not modelled as a region, so a stroke planned as glass runs
at the wrong offset on a sash window. Until it is modelled, a sash window is out
of scope rather than silently mis-planned. A sill is not a modelling gap but an
obstruction: it enters from the bottom of a stroke, it is why the lowest
`0.25 m` is best-effort, and it needs its own case so a stroke that hits it
fails loudly.

2026-11-02

### 07. The job counts windows, and a window face is the unit of a working position

**Decided:** a window is the unit of the job — the job counts it, the window
order orders it, and job completion judges it. A window carries one or more
window faces, and a window face is the unit of a working position: each window
face is approached, planned, and cleaned from its own position. Within a window
the window faces are ordered by the same rules that order windows.

**Why:** the glossary already calls a bay one window with its own roof, cheeks,
and glazing. A canted bay's cheeks sit at `45` degrees to the front, and a cheek
cannot be reached square-on from the position that reaches the front: the brush
meets it at grazing incidence and the carrier approaches obliquely. So the robot
repositions per window face, and the window face, not the window, is what a
working position reaches. Counting window faces as separate windows would
compute three independent positions for one projection and let the window order
interleave them with the rest of the house.

**Rejected:** a bay as three windows, which is what the pane-id prefix produces
today; one working position per window with the mast yawing to the cheeks, which
meets a cheek at `45` degrees and foreshortens the brush by the same factor.

**Consequence:** the pane-id prefix no longer identifies a window. `window_id`
identifies the window, a `window_face_id` names the window face, and
`WindowTargetSet` is per window face with the window as the group of them. A
window order entry expands to its window faces' working positions, and the
reposition between window faces is a support cycle like any other.

2026-11-02

### 08. Pane coverage credits the compression the pass holds

**Decided:** the plan uses `0.005 m` as its design compression against the pane,
inside the accepted `0.002`–`0.020 m` range. The pane coverage swath is the
engaged width at the compression the pass actually holds, `2√(2Rδ)`, not a fixed
`0.010 m`; the credit uses the measured compression. A plan that needs a wider
swath uses more strokes rather than more press.

**Why:** `0.010 m` is more press than the cleaning needs. It puts the brush, the
pane, and the return at more risk, and the extra compression does not clean
more. `0.005 m` engages about `0.071 m` of the `0.127 m` bed, which is a
workable swath; the measured compression decides what was actually swept.

**Rejected:** crediting a fixed design compression the pass did not hold, which
credits glass the bed never touched; pressing harder to widen the swath, which
risks the brush and the pane.

2026-11-02

### 09. Every plastic member on the glass is a frame region, and the sill is best-effort

**Decided:** `build_window_target` derives one `FrameRegion` for every
window-owned scene box whose `scene_object_type` is `WINDOW_FRAME` — the plastic
members that hold the glass. The rectangle is the box projected onto the window
face, and the region carries the member's `proud_of_glass_m`:

| Scene member | `CleaningStrokeRegion` |
| --- | --- |
| `{window}.frame.top` | `FRAME_TOP` |
| `{window}.frame.bottom` | `FRAME_BOTTOM` |
| `{window}.frame.west`, `{window}.frame.east` | `FRAME_STILE` |
| `{window}.mullion.*` | `FRAME_MULLION` |
| `{window}.transom.*` | `FRAME_TRANSOM` |

The lintel and the reveal are `ELEVATION_WALL` wall returns, and the projecting
sill is `WINDOW_SILL`; none of them is a plastic member, so none of them is a
region. The sill is recorded best-effort beside the lowest `0.25 m` of glass
([CLN-009](../../../prd.md#cleaning)) and no stroke is planned for it until its
own case exists.

The top rail is a region like every other plastic member, and the top pass is
its repeated horizontal sweep; `top_sweep_count` stays the repeat count. A
top-pass stroke names the top rail's `region_id`.

Every region above the reachable floor is required. `plan_window_pass`
preflights each region on the measured mast at the working position: every lane
target must solve inside the stroke envelope and the joint travel, and the boom
line must clear every other window member by `BOOM_CLEARANCE_M`. A required
region that fails is a planning failure (`FRAME_REGION_UNREACHABLE`) and the
window face is not attempted; the plan never drops the region and cleans the
glass alone. A region whose lanes lie below the reachable floor is best-effort,
exactly as the lowest `0.25 m` of glass is
([CLN-009](../../../prd.md#cleaning)): its lane stops at the floor or it emits
none, and the result records it.

The pass is complete when every region above the reachable floor has a credited
stroke.
`WindowCleaningResult` carries one `FrameRegionOutcome` per region — its
`region_id`, its planned and credited strokes, and whether it is complete — and
`frame_pass_complete` is true only when every outcome is complete.

**Why:** the frame the robot cleans is the plastic on the glass: the top rail,
the bottom rail, the stiles, the mullions, and the transoms. The lintel and the
reveal are wall returns, and the sill is the stone ledge; all three are outside
the plastic member set the scene already types as `WINDOW_FRAME`. Before this,
`frame_regions` was always empty and `frame_surfaces` was never widened, so the
planner could emit only the top pass and the glass, and a glass-only pass
reported itself complete.

The members stand at different depths along the shared normal, so one plane
presses through the member it aims at
([06](#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
The scene already emits every plastic member as a box with its exterior depth,
so the derivation is exact at P0 and needs no segmentation.

**Rejected:** deriving every proud box, which pulls in the stone lintel and the
projecting sill; a fixed member list per window, because windows differ;
treating the frame as best-effort, which is what let a glass-only pass call
itself complete; deriving the regions from perception at P0, when the declared
scene is exact and perception is a P1 channel.

**Consequence:** `TopFirstWindowPlanner.frame_surfaces` is retired: the derived
region set is the enable set, and `plan_window_pass` refuses the face when a
required region cannot be reached. `CleaningStrokeRegion` gains `FRAME_BOTTOM`
and `FRAME_TRANSOM`, `FrameRegion` carries its own `proud_of_glass_m`, and
`RegionContactDepths` applies that offset per region instead of per class. The
plan view draws each frame stroke at its region's depth, so a missing member is
a visible gap. A window whose required members cannot be reached is skipped
instead of being cleaned glass-only.

2026-11-02

### 10. A wall return is never touched, and an edge member is swept by the side

**Decided:** a wall return — the reveal and the lintel, every window-owned
`ELEVATION_WALL` box that stands in front of the frame — is a hard obstacle. No
part of the head, neither its rigid box nor its bristle bed, touches one at any
tick of any stroke. A contact is a failure: the stroke fails, the run records
it, and it is never reported as a tolerated overhang, a graze, or best-effort.
The plan keeps the head clear of every return on the lane's cross axis, and it
shortens the stroke where a return crosses the stroke's long axis.

A plastic member beside a return is swept by the **side of the brush**. As the
bed travels along the member, the part of the bed that overlaps the member
wipes it; the member does not have to sit under the bed's centre or on its
tangent line. The lane moves inboard until the head clears the return, and the
bed's side still overlaps the member — a brush is a brush. Strict centring is
not required, and a member beside a return is not dropped for being off-centre.

At run time the executor is the authority, not the plan. It measures the head
and the bed against the same returns each tick and fails the stroke on contact,
recording it, so a tracking error cannot drive the head into a reveal or a
lintel. A waypoint that would enter a return is not driven; the stroke stops
there.

**Why:** on `house.window.front.centre-east` at seed `801`, `reveal.west` is an
`ELEVATION_WALL` box at `u ∈ [-0.110, -0.060]` and `reveal.east` at
`u ∈ [1.372, 1.422]`, both standing `60 mm` in front of the frame face, and the
lintel spans `u ∈ [-0.190, 1.502]` from `v = 1.540` upward at `250 mm` of
exterior depth. The stile lane used to be centred on its member at `u = -0.055`;
with a `0.38 m` bed that reaches `u ∈ [-0.245, 0.135]`, and the head box reaches
further, so both the bed and the head crossed the reveal. The top pass ran at
`v = 1.485`, with the head's box reaching into the lintel's underside. Moving
the stiles inboard to `u = 0.160` and `1.152` and lowering the top pass to
`v = 1.440` keeps the head's box clear in the pane plane, with the bed's side
still over the `110 mm` stile.

The member is cleaned by that side, not by the bed's centre line. At the placed
stile lane the bed's end is over the stile and the tufts there carry `3` to
`13 mm` of lateral compression while the carrier gap at the member's plane
reads zero. A credit rule that demands the gap at the member's centre discards
a real wipe, and centring the member is impossible anyway: a `0.38 m` bed on a
`110 mm` stile beside a `60 mm` reveal cannot centre without the head entering
the reveal.

The measured guarantee is not in the plan alone. Running the two placed stiles
through the executor, the head was still in contact with the lintel for `1871`
ticks and with `reveal.west` for `144` ticks: the in-plane tracking error
reaches tens of millimetres at a stile waypoint, more than the clearance the
lane can spare between the member and the return. The contact is also why the
press never seats — the actual tuft compression peaked at `0.6 mm` while the
carrier-gap channel reported up to `24.6 mm`, because the head was resting on
the lintel instead of the pane. A 30 mm plan clearance did not remove the
contact (`1480` lintel ticks, `93` reveal ticks), so the executor's measured
contact is the invariant, not a tuning of the lane.

**Rejected:** treating a wall return as a harmless overhang, which is what let
the bed sweep the reveal; refusing every window whose stiles sit beside a
reveal, because the brush's side reaches them; demanding the member be centred
under the bed, which is impossible beside a return; crediting only the carrier
gap at the member's centre line, which discards a real side wipe.

**Consequence:** `WindowGeometry` carries `wall_returns`, derived from the same
projected member extents as the regions. `TopFirstWindowPlanner.region_lanes`
takes them, splits them into cross blockers and end trimmers, and trims the top
pass as well as the frame strokes; a required region that emits no lane is still
`FRAME_REGION_UNREACHABLE`, and a top pass with no admissible line is withheld.
A frame stroke is held to its lane centre rather than to its whole footprint,
because the bed's centre deliberately sits over the glass beside an edge member.
The executor fails a stroke on a measured wall contact and records the fault.
Frame-member credit is the brush footprint that passed over the member, clipped
to the member's rectangle, so a side wipe counts without a gap at its centre.
Any part of the brush that lands on the target counts: a brush cleans wherever
it lands, not only under its centre. Credit accrues per pass at the height that
pass covers, and the region's credited area is the union of its passes, so a
stroke that covers part of a member credits that part and not the whole. The
depth map's layers name the layer under the footprint at each height, which
is how the member's layer is credited apart from the glass beside it.

2026-11-02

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

## Resolved questions

- Is a canted bay part of P0? *Answered (owner, 2026-11-02):* yes for cleaning.
  A window may have several window faces and each window face is a complete
  static pass
  ([07](#07-the-job-counts-windows-and-a-window-face-is-the-unit-of-a-working-position)).
  The scene still excludes `complex-glazing` panes by rule, which is a scene gap
  to close, not a cleaning scope question.
- For a large or cluttered window, what is the cleaning target: a set of
  cleanable regions, each required or best-effort, rather than one rectangle?
  What derives the set from the panels and the exterior members, and what does
  "complete" mean over it? *Answered (owner, 2026-11-01):* the target is the
  whole window; the policy partitions it into cleanable regions from the terrain
  and reach, and job completion stays the job specification's required panes
  ([05](#05-the-region-partition-is-a-policy-decision-job-completion-is-the-whole-window)).
- Is the window frame, including the top pass, part of P0 cleaning? *Answered
  (owner, 2026-11-02):* yes. Pane completion is glass and frame; a glass-only
  pass is incomplete, and the acceptance case names both
  ([requirements](requirements.md#a-rectangular-pane-and-its-frame-complete-inside-their-bounds)).
- Does the P0 cleaning acceptance run the water and rinse path? *Answered
  (owner, 2026-11-02):* no. The P0 pass is dry and water is not modelled; water
  and rinse are P2 ([requirements](requirements.md#out-of-scope)).
- Is pane coverage measured at the design compression or the held compression?
  *Answered (owner, 2026-11-02):* at the held compression, with `0.005 m` as the
  design compression
  ([08](#08-pane-coverage-credits-the-compression-the-pass-holds)).
