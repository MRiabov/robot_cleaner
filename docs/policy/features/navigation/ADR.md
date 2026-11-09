# Navigation decisions

Numbered decisions owned by the navigation feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. Job site geometry uses the job site frame

**Decided:** `Point2D` values are metres in the job site frame: a right-handed
plane whose origin and alignment are chosen by whoever produces the geometry.
`SiteGeometry`, `LocalizationEstimate`, and `WindowApproachPose` carry one
shared `frame_id` for a single navigation check, and `Trajectory2D` carries its
start and target points in that frame. The check never transforms, infers, or
silently remaps a frame; a mismatch rejects the trajectory.

**Why:** polygon and segment checks then need no simulator, and every source of
job site geometry, from oracle truth to a later estimated map, uses the same
coordinate frame.

**Rejected:** the simulator's own coordinates, which leak backend indices into
policy; global GNSS coordinates, which are not precise enough near residential
property lines to be the only source.

2026-07-11

### 02. A refused trajectory pauses in place and never produces an exit path

**Decided:** when a trajectory is refused, the workflow stops the robot where it
is, records the reason with the geometry revision, and ends that attempt. It
does not search for an alternative route, a recovery pose, or a way back, and
the terminal pose is reachable only through the same check from the current
position. A fault, a lost connection, and the end of a job all take the same
path.

**Why:** the recovery route is exactly where an autonomy bug turns into a robot
on the public road. Stopping in place is bounded and inspectable, and a person
can then move the machine under local manual transit.

**Rejected:** a fallback route computed by the same checker that just refused
the primary one; driving to the nearest edge and stopping there, which moves
toward the failure rather than away from it.

2026-10-30

### 03. The working position is derived, not a constant

**Decided:** the position a window is worked from is searched from the window's
qualified approach pose, and a candidate is accepted only when all three hold:
every planned stroke is inside the mast's permitted stroke at the elevation it
needs, the boom and the brush envelope clear the front elevation and the
projecting members, and the pose keeps the tipping margin the stability gate
requires. The
smallest change from the approach pose that satisfies the three wins.

**Why:** the stand-off is not free at every height. Standing close reaches more
pane but leans the mast toward the wall, and the closer the base the more of the
stroke the envelope withholds; standing back is more upright but the pane leaves
the reachable set. The reachable span is the meeting point of the mechanism's
stroke curve, the head's envelope, and the tipping margin, so a number chosen
once cannot describe it. Measured on seed 801, a stand-off scored on pane
coverage alone chose `+0.30 m` from the approach pose, where the boom bore on
the wall and the front outrigger was pushed below its deployment interlock;
a metre further back could not reach `80 %` of the pane. Both are working
positions that fail a different condition, and neither is visible to a search
that scores pane coverage only.

**Rejected:** a constant stand-off per window shape, which cannot be right at
two heights; scoring candidates by pane coverage alone, which is what the
policy did before this entry.

**Superseded in part 2026-11-01 by**
[04](#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score):
the choice among feasible working positions is the lexicographic order in that
entry, not the smallest change from the approach pose.

2026-11-01

### 04. The working-position cost is a lexicographic order, not a weighted score

**Decided:** a working position is feasible only when the cleaning planner can
seat every stroke inside the accepted gap range, the mast reaches it, the boom
and brush envelope clear the building, it keeps the per-edge tipping margin, and
it lies in the stay region. Among the feasible plans the choice is
lexicographic: the highest worst-edge margin, then the smallest support-cycle
and travel cost, then the boom angle nearest the field technician's `20` to `40`
degrees from the pane. The number of working positions is derived from the
region cover the policy constructs and priced by the support-cycle cost; it is
not a separate criterion.

**Why:** the field technician's practice is not the closest stand-off. About
`20` to `40` degrees from the pane — `50` to `70` degrees above the ground —
keeps the head observable, clears the sill, and lets the rinse water run down.
The closest position puts the mast steep, hides the head, and gives no sill
clearance. The criteria are ordered rather than weighted because no one can
defend a weight vector: a failure can be a margin that is too small or a cycle
that is too long, and the order makes the tie-break explicit. The number is not
an objective: for each region the feasible positions cover a span set by the yaw
tolerance and the brush width, the number is the size of that cover, and each
position's retract-drive-deploy cycle is already in the travel cost.

**Rejected:** the smallest change from the approach pose, which optimizes for
proximity and is the reason the earlier search chose a stand-off that bore on
the wall; a weighted sum of margin, travel, angle, and count, which needs
weights nobody can defend; "fewest working positions" as a tie-break, because
the number is derived and the cycle cost already prices it.

**Consequence:** [03](#03-the-working-position-is-derived-not-a-constant)'s
"smallest change" is superseded in part. The search returns the feasible set or
plan and the cost order selects from it; the measured outputs are the margin,
the cycle and travel, and the angle.

2026-11-01

### 05. A working position requires ground that carries the stance

**Decided:** a working position is feasible only when, in addition to
[04](#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)'s
reach, clearance, and per-edge margin, all of these hold: the chassis footprint
and the deployed outrigger pads stand on terrain whose support suitability
carries the stance; no obstacle or protected scene object occupies the footprint
or a pad; the terrain slope and cross-slope at the stance are inside the
planning bound; and the predicted per-edge margin clears each edge's requirement
at the worst pose of the planned pass. The search consumes the stay and no-go
geometry as a feasibility filter, so a position outside the stay region or
inside a no-go buffer is never reported as feasible. The route gate still checks
the path to it, and the runtime gate re-checks the stance with measured tilt and
support loads. A measurement that disagrees with the planning prior beyond the
bound re-plans.

**Why:** the earlier search assumed level ground and a support field already
suitable, because the spawned approach pose carried one. That is true at the
approach and false at the working position on a slope, a soft patch, or a spot
occupied by a projecting sill, a hedge, or garden furniture. Reach alone then
chooses a position the machine cannot stand on. The margin also changes across
the pass as the mast extends and the brush presses, so the parked pose is not
the whole question.

**Rejected:** assuming the approach pose's support field, which is the current
search; using the terrain slope as the gate's input instead of the measured
tilt; scoring candidates by reach and leaving support to a later refusal;
letting the route gate be the only stay-region check, which would report a
window face workable from a position the robot cannot legally occupy.

**Consequence:** `plan_working_position` returns no feasible position when none
passes, and `WorkingPosition` carries the limiting edge and margin and the
stance slope. The window face workability predicate reads that result, and the
route gate remains the path authority.

2026-11-02

## Open questions

- [02](#02-a-refused-trajectory-pauses-in-place-and-never-produces-an-exit-path)
  stops the robot where it is. Near the job site edge, is pausing safer than a
  bounded retreat into the region, and does a retreat risk contradicting the
  field technician's intent?
- A window is worked from one stand-off or a sequence of working positions? The
  fixed head makes base yaw brush obliquity, so a wide pane may need several
  working positions in the same window; the answer changes
  [03](#03-the-working-position-is-derived-not-a-constant), `WorkingPosition`,
  and the route target.

### 06. A window face is the unit of a working position

**Decided:** a window face is the unit of a working position. Each window face
is approached, planned, and cleaned from its own position, and the reposition
between two window faces of one window is a support cycle like any other.

**Why:** a canted bay's cheeks sit at `45` degrees to the front, and a cheek
cannot be reached square-on from the position that reaches the front: the brush
meets it at grazing incidence and the carrier approaches obliquely. The window
face, not the window, is what a working position reaches.

**Rejected:** one working position per window with the mast yawing to the
cheeks, which meets a cheek at `45` degrees and foreshortens the brush by the
same factor.

**Consequence:** the working-position search runs per window face, and the
support cycle between a window's faces is priced into that search. What the job
counts is
[window-order ADR 04](../window-order/ADR.md#04-the-job-counts-windows), not
this entry.

2026-11-02

## Resolved questions

- Does the working-position search consume the stay region, or does the route
  gate refuse a working position outside it? *Answered (owner, 2026-11-02):* the
  search consumes the stay region as a feasibility filter, and the route gate
  still checks the path to the chosen position
  ([05](#05-a-working-position-requires-ground-that-carries-the-stance)).
- What cost selects among the feasible working positions — worst-edge margin,
  travel, the support cycle between working positions, brush obliquity, or
  stroke count? *Answered (owner, 2026-11-01):* a lexicographic order — feasible
  plans only, then the highest worst-edge margin, then the smallest
  support-cycle and travel cost, then the boom angle nearest the field
  technician's `20` to `40` degrees from the pane. The number of working
  positions is derived from the region cover the policy constructs and priced by
  the support-cycle cost, not a tie-break
  ([04](#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)).
- Is the preferred working angle the middle of the feasible part of the working
  elevation band, or a stated angle range? *Answered (owner, 2026-11-01):* the
  field technician's practice is `20` to `40` degrees from the pane, `50` to
  `70` degrees above the ground, for observability, sill clearance, and the
  rinse path; the fixed head's pitch tolerance covers the vertical component and
  the horizontal yaw is the working-position constraint
  ([04](#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)).
