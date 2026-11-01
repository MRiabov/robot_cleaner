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

2026-11-01

## Open questions

- [02](#02-a-refused-trajectory-pauses-in-place-and-never-produces-an-exit-path)
  stops the robot where it is. Near the job site edge, is pausing safer than a
  bounded retreat into the region, and does a retreat risk contradicting the
  field technician's intent?
- A window is worked from one stand-off or a sequence of stations? The fixed
  head makes base yaw brush obliquity, so a wide pane may need several base
  positions in the same window; the answer changes
  [03](#03-the-working-position-is-derived-not-a-constant), `WorkingPosition`,
  and the route target.
- What cost selects among the feasible stations — worst-edge margin, travel, the
  support cycle between stations, brush obliquity, or stroke count? The answer
  replaces [03](#03-the-working-position-is-derived-not-a-constant)'s smallest
  change from the approach pose and changes the navigation policy and the
  working-position data model.
- Is the preferred working angle the middle of the feasible elevation band, or a
  stated band? It changes
  [03](#03-the-working-position-is-derived-not-a-constant) and the data model.
- Does the working-position search consume the stay region, or does the route
  gate refuse a station outside it? It changes whether the refusal belongs to
  the route check or to the stand-off search.
