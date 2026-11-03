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

**Amended (2026-11-03):** the quantity measured is the area, not a centroid. The
pass is credited from the footprint the bed laid on the target, whatever part of
the bed touched
([12](#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it)). Neither the
mean of every tip nor the centroid of the engaged tips is the point a waypoint
is corrected toward or the basis of credit: both are points on a bed whose
contact is a patch, and a patch has an area. The engaged set still localises
contact for the press, and the carrier's nominal rectangle is still not a
contact.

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

**Moved (2026-11-03):** job completion over a window belongs to
[window-order ADR 03](../window-order/ADR.md#03-job-completion-is-the-whole-window-not-the-region-set),
which is the whole of this decision. What stays here is the region set that
partition hands one window face's pass.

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
| Tool pose | the cleaning-head camera on the mast ([hardware mechanism](../../../hardware/mechanism.md#brush-pose)), or the kinematics when it is unavailable |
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

**Moved (2026-11-03):** the two halves of this title are two decisions. The job
counts windows in
[window-order ADR 04](../window-order/ADR.md#04-the-job-counts-windows); a
window face is the unit of a working position in
[navigation ADR 06](../navigation/ADR.md#06-a-window-face-is-the-unit-of-a-working-position).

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
members that hold the glass. A `KINEMATIC_VISUAL` member, such as a
between-glass [Georgian bar](../../../glossary.md#georgian-bar), is not on
the exterior face and is not a region. The rectangle is the box projected onto
the window face, and the region carries the member's `proud_of_glass_m`:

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
The general mechanism limit that applies to every mast step, not only a planned
stroke, is
[the mast guardrail](../../../runtime/features/mast-guardrail/README.md); this
decision keeps the plan-side lane rule and the waypoint-level refusal. The plan
keeps the head clear of every return on the lane's cross axis, and it shortens
the stroke where a return crosses the stroke's long axis.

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
The executor fails a stroke on a measured wall contact and records the warning,
not a machine fault.
It also reads the mast guardrail report each tick: a guard hold on an axis the
step needed stops the stroke and re-observes, and the clamp is recorded, because
a correct guard prevents the measured contact that used to be the only witness.
A report that the measured pose is already inside a clearance is a retreat, not
a pause: the executor commands the escape before it re-observes, and the stroke
does not resume until the clearance is restored.
Frame-member credit is the brush footprint that passed over the member, clipped
to the member's rectangle, so a side wipe counts without a gap at its centre.
Any part of the brush that lands on the target counts: a brush cleans wherever
it lands, not only under its centre. Credit accrues per pass at the height that
pass covers, and the region's credited area is the union of its passes, so a
stroke that covers part of a member credits that part and not the whole. The
depth map's layers name the layer under the footprint at each height, which
is how the member's layer is credited apart from the glass beside it.

### 11. A cleaning pass goes down or across; up is a return

**Decided:** a cleaning pass runs downward or side to side. An upward move is a
non-cleaning return: the brush is lifted or backed off, it carries no cleaning
credit, and it is only made after a downward pass. A down pass followed by an
up return on the same line is the normal pair.

**Why:** that is how a window is cleaned by hand: the tool works down the pane
or across it, so the water runs ahead of the brush instead of back over the pane
surface just cleaned. The direction is the rule even where the mechanism makes
it hard. On the current mast a downward stroke asks the extension axis to
retract under the loaded brush; the measured cost is `0.87–0.91 mm` of
retraction per mm of descent, and the axis holds only `2.5 mm` of error against
`200 N`. The existing pane coverage bands therefore sweep upward. That is a
mechanism workaround, recorded in the development context, not the rule: a
downward cleaning pass that stalls is a mechanism gap to close, not a reason to
clean upward.

**Rejected:** cleaning upward because the extension cannot retract; that makes
the mechanism's limitation the cleaning policy, and it runs the brush back over
the pane surface it just cleaned.

**Consequence:** a `CleaningStroke`'s start-to-end order is the cleaning
direction, and the executor's return move is not credited. A planner that emits
an upward cleaning pass is out of spec until the mechanism can hold a loaded
downward pass. The upward pane coverage bands are a recorded exception; glass
and frame strokes move to downward passes when the extension axis can retract
under load.

2026-11-02

### 12. A pass covers an area; a waypoint is one sample of it

**Decided:** a cleaning pass is judged on the area the brush covered, not on the
line its reference point followed. A stroke is a planned region plus a
discretisation of that region into waypoints; the waypoints exist because the
mast is commanded to poses, and they are neither the thing cleaned nor the thing
credited. A pass's credit is the union of the footprints it laid on the target,
and the discretisation is an approximation that the credit corrects.

**Why:** at the working compression the bed lays a swath about `0.10 m` wide,
and the waypoint grid samples that swath at points. Judging the pass at the
sample lets a systematic offset fail a stroke whose swath covered the member
completely, and crediting the sample credits a line where the brush laid a
swath. The area is also the only quantity that survives the mechanism changing:
a finer grid, a slower stroke, or another approach angle changes the samples and
not the area.

**Rejected:** judging a stroke by waypoint error, which turns an offset between
the commanded point and the touched area into a failed pass; treating the
waypoint list as the pane coverage, which credits a path rather than a sweep.

**Consequence:** `ON_PLAN` reports how far the swept footprint sat from the
planned one and does not fail a stroke whose footprint stayed on the target. The
predicates that decide credit read the footprint
([10](#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
The lowest `0.25 m` stays best-effort under requirement 7: a pass that misses it
still credits the area it covered.

2026-11-03

### 13. The brush is preloaded, and the press rides out the wobble

**Decided:** the bristles are compressed against the pane before the stroke
starts and held through it. The preload sits above the head's measured wobble
over the stroke's working elevation band, so the contact patch does not open on
the rebound, and below the carrier bound. A pass that loses the preload fails.
The wobble amplitude and the restitution of the mast and the bristles are
measured for the machine; a press sized on an assumed wobble is not a press.

**Why:** a brush that touches only on the down-beat of the head's motion cleans
for part of the stroke and hands the machine an impact instead of a load. The
preload also sets the reaction the stance sees: a loaded brush pushes the mast
back along the pane normal, into the direction the front outriggers carry, while
an intermittent touch is a series of impulses the stance has to absorb.

**Rejected:** pressing to a chosen compression without measuring the wobble and
letting the stroke run at whatever gap the mechanism settles to; a spring
preload at the head, which adds a compliant element between the mast and the
point that is measured.

**Consequence:** the press has a floor and a ceiling — above the measured
wobble, below the carrier bound
([06](#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression))
— and a run reports the held gap, the wobble it was sized against, and the
swing it saw. The press starts preloaded rather than settling into contact after
the first waypoint.

2026-11-03

### 14. The contact bound spends the measured deflection when the channel is available

**Decided:** the `18 mm` operating window below first contact stays the window,
and it is spent on the pane-surface estimate and on the mast deflection. When
the [brush pose](../../../hardware/brush-pose.md) channel is available the
deflection term is the measured value; when it is unavailable the assumed term
stands and the bound is the one
[06](#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
sets. A run names which term it spent.

**Why:** the recorded reference is `0.113 m` of tip deflection at `6.5 m` reach
under a `5 N` transverse load, which is `6.3` times the whole window
([the derivation](../../../../scripts/numeric-derivation/hardware/brush_pose/derive.py)).
One assumed number cannot hold across the working elevation band without either
refusing full reach under load or over-bounding the press everywhere else. The
measured term changes with the pose the machine is actually in, so the window is
spent where the machine is rather than where the worst case is.

**Rejected:** keeping the assumed term and refusing full reach under a
pane-normal load, which gives up the top of the working elevation band; deriving
the deflection from the joint load, which is the same kinematic chain that
misses the bending; spending the optical value without a fallback, which makes a
lost channel more dangerous than no channel.

**Consequence:** the executor reads the measured deflection and the channel
state together, and a missing, stale, or degraded value returns to the assumed
term instead of to zero. The pane-surface estimate is unchanged, and the hard
bound below contact is unchanged. Which term a pass spent is reported with the
held gap and the wobble the preload was sized against
([13](#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble)).

2026-11-03

## Open questions

- Is a bounded swivel on the head worth adding? The head is fixed to the boom
  and the convex bed carries the pitch
  ([hardware ADR 12](../../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)),
  and a cylinder is invariant under a turn about the contact normal, so the
  engaged width does not change with a swivel. What it would add is the choice
  of the contact line's direction through a stroke; what it costs is a larger
  swept box at the `0.010 m` reveal clearance that already fails. Answering this
  changes a hardware decision, not only a cleaning one.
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
