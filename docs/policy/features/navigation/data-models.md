# Navigation data models

## Models

### `Point2D`

One point in metres in the job site frame: `x_m` and `y_m`.

### `Polygon2D`

A simple closed region, `vertices` as an ordered list of `Point2D` without a
repeated closing point. The producer refuses fewer than three vertices, a
repeated vertex, zero enclosed area, and a self-intersecting edge.

### `LocalizationEstimate`

Where the policy believes the robot is: `position` as `Point2D`, `frame_id`
(default `site.local`), `confidence` in `[0.0, 1.0]`, and `observed_at_s` in
simulation seconds. It is an estimate, not the exact simulated pose, and it is
never replaced by one.

### `WindowApproachPose`

The pose the robot drives to for one window: `window_id`, `position` as
`Point2D`, `frame_id` (default `site.local`), and `heading_rad` in
`[-3.14, 3.14]`, default `0.0`.

### `Trajectory2D`

A bounded piecewise-linear route as `points`, including its start point. The
producer refuses fewer than two points and a zero-length segment.

### `SiteGeometry`

The operating geometry for one revision.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `geometry_revision` | text, non-empty | Revision of this geometry |
| `frame_id` | text, default `site.local` | Job site frame |
| `stay_region` | `Polygon2D` | Where the robot may be |
| `no_go_regions` | `Polygon2D` list, default empty | Where it may not be |
| `safe_completion_pose` | `Point2D` | Terminal pose of an autonomous job |
| `semantic_confidence` | ratio in `[0.0, 1.0]` | Confidence in the regions |
| `observed_at_s` | simulation seconds, `>= 0` | When the geometry was observed |

### `NavigationPolicyConfig`

The versioned thresholds for one check: a semantic and localization confidence
floor of `0.8`, a maximum age of `0.5 s` on each, a `0.3 m` stop buffer, and a
maximum linear velocity of `0.2 m/s`.

### `NavigationAuthorization`

The inspectable result of one check: `authorized`, and `reason` as a
`NavigationRejectionReason`. An authorized result carries no reason, and a
refusal carries exactly one.

### `WorkingPosition`

Where a window face is worked from, and what that position can reach.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `standoff_m` | metres, signed | Distance from the qualified approach pose along the approach heading; positive is closer to the wall |
| `reachable_lower_y_m` | metres, `>= 0` | Lowest pane point a planned stroke can seat on |
| `reachable_upper_y_m` | metres, `> lower` | Highest point the brush can seat on, sampled above the glass for the top-frame pass |
| `reachable_pane_coverage_ratio` | ratio in `[0.0, 1.0]` | Pane the planned strokes can cover from here |
| `meets_minimum_pane_coverage` | boolean | Whether the ratio clears the configured minimum |
| `worst_edge_margin_g` | ratio of `g`, `>= 0` | The limiting predicted margin at the worst pose of the pass |
| `limiting_support_edge` | support id pair, optional | The edge that set the limiting margin |
| `stance_slope_rad` | radians, `>= 0` | The planning slope at the chosen stance |

The stand-off is a distance from a pose that already carries the position and
the heading, not a pose of its own. A returned position is feasible: the stance
stands on support-suitable ground, it lies in the stay region, the planning
slope and the per-edge margin hold across the pass, every required stroke is
inside the permitted stroke, the boom and brush envelope clear the building, and
the required regions are covered. A candidate that fails any one is refused,
not clamped
([ADR 05](ADR.md#05-a-working-position-requires-ground-that-carries-the-stance)).

### `WorkingPositionRejection`

The best candidate that failed, and the condition it failed first.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `standoff_m` | metres, signed | The candidate's stand-off |
| `reason` | [`WindowFaceWorkabilityReason`](../../architecture.md#windowfaceworkabilityreason) | The first failed check, in the fixed priority |
| `worst_edge_margin_g` | ratio of `g`, `>= 0`, optional | The candidate's limiting margin, when it got that far |
| `limiting_support_edge` | support id pair, optional | The edge that set the limiting margin |
| `reachable_pane_coverage_ratio` | ratio in `[0.0, 1.0]` | Pane the candidate's strokes can cover |

### `WorkingPositionSearch`

The search result for one window face.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `positions` | ordered `WorkingPosition` list | Feasible positions, best first; empty when none is feasible |
| `rejection` | `WorkingPositionRejection`, optional | The best failed candidate; present exactly when `positions` is empty |
| `map_revision` | text, non-empty | The estimated map the search read |
| `mechanism_revision` | text, non-empty | The measured mechanism the search read |

`plan_working_position` returns this search. The
[`WindowFaceWorkability`](../../architecture.md#windowfaceworkability) result
composes it with the window face's structural regions and the freshness of the
map and the mechanism.

## Enums

### `NavigationRejectionReason`

| Value | Meaning |
| --- | --- |
| `SEMANTIC_CONFIDENCE_LOW` | Geometry below the minimum confidence |
| `SEMANTIC_GEOMETRY_STALE` | Geometry older than the maximum age |
| `LOCALIZATION_CONFIDENCE_LOW` | Estimate below the minimum confidence |
| `LOCALIZATION_STALE` | Estimate older than the maximum age |
| `FRAME_MISMATCH` | Two inputs in different job site frames |
| `TRAJECTORY_START_MISMATCH` | The route does not start where the robot is |
| `TARGET_MISMATCH` | The route does not end at the approach pose |
| `START_OUTSIDE_STAY_REGION` | The start point is outside the stay region |
| `TARGET_OUTSIDE_STAY_REGION` | The approach pose is outside the stay region |
| `TRAJECTORY_LEAVES_STAY_REGION` | A route point is outside the stay region |
| `NO_GO_REGION` | A segment enters a no-go region |
| `BOUNDARY_BUFFER` | The route is inside the buffer of the job site edge |
| `NO_GO_BUFFER` | The route is inside the buffer of a no-go region |
| `RUNTIME_COMMAND_REJECTED` | The runtime refused the drive actuator command |

## Invariants

1. Every distance is metres in one job site frame. A frame id is always present,
   and two different frame ids never meet in one check.
2. A route starts at the localization position and ends at the approach pose, so
   a check covers the whole motion rather than its destination alone.
3. Confidence is a ratio in `[0.0, 1.0]`, and an age is a simulated duration. A
   future-dated estimate is refused, not clamped.
4. The buffer is applied to the job site edge and to every no-go region, and it
   is positive.
5. An authorized result has no reason and a refusal has exactly one; the pair is
   never both filled or both empty.
6. The geometry revision is recorded on every decision event, so a decision can
   be traced to the region that allowed it.
7. The terminal pose is a point in the stay region, reached through the same
   check, and it is never a route out of the job site.
