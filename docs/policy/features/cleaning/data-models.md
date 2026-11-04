# Cleaning data models

## Models

### `WindowAssembly`

One window, which is one or more window faces. It is what the job counts, the
window order orders, and job completion judges
([ADR 07](ADR.md#07-the-job-counts-windows-and-a-window-face-is-the-unit-of-a-working-position)).

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `window_id` | text, non-empty | The window the job counts |
| `window_faces` | ordered window face list, at least one | Each window face is a `WindowTargetSet`: its geometry, its frame, and its qualified approach pose |

An ordinary window has one window face. A canted bay has three — a front and two
cheeks at `45` degrees — and each is cleaned from its own working position.

### `PaneGeometry`

The cleanable rectangle of one pane, in a named pane-local frame.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `pane_id` | text, non-empty | Stable pane identifier |
| `frame_id` | text, non-empty | The pane-local frame the geometry lives in |
| `width_m` | metres, `> 0` | Cleanable width |
| `height_m` | metres, `> 0` | Cleanable height |

### `PanePoint`

One point in the pane-local frame: `x_m` and `y_m` in metres, origin at the
lower-left corner, `+x` right and `+y` up when looking at the exterior face.

### `ExteriorMemberInterval`

A vertical member that crosses the pane, such as a glazing bar standing proud of
the glass: `member_id`, `lower_x_m`, and `upper_x_m` in the pane-local frame.
The upper bound must exceed the lower bound, otherwise the interval is refused.

### `FrameRegion`

One cleanable plastic member of the window, in the window-local frame.
`build_window_target` derives one from every window-owned scene box whose
`scene_object_type` is `WINDOW_FRAME`
([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `region_id` | text, non-empty | The scene object's semantic id |
| `contact_region` | `CleaningStrokeRegion` | The member class; never `GLASS` |
| `lower_x_m`, `upper_x_m`, `lower_y_m`, `upper_y_m` | metres in the window-local frame | The member's rectangle projected onto the window face |
| `proud_of_glass_m` | metres, `>= 0` | The member's exterior depth minus the glass front |

Every derived region is required: a region without a credited stroke makes the
frame pass incomplete. The projecting sill is not a region; its cleanable face
is its top, and
[ADR 06](ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
keeps it a best-effort obstruction with its own case.

### `WindowWallReturn`

One wall return the window owns, projected onto the window face
([ADR 10](ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)).
A reveal or a lintel is an `ELEVATION_WALL` scene box, not a plastic member: it
stands in front of the frame and no part of the head may touch it. A contact is
a stroke failure, not a tolerated overhang.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `return_id` | text, non-empty | The scene object's semantic id |
| `lower_x_m`, `upper_x_m`, `lower_y_m`, `upper_y_m` | metres in the window-local frame | The return's rectangle projected onto the window face |
| `exterior_depth_m` | metres, `>= 0` | The return's most outward depth, from the glass front |

Both bounds must exceed their lower pair, otherwise the return is refused.

### `WindowGeometry`

The cleanable geometry of one window face, derived from the scene: `window_id`,
`frame_id`, `width_m`, `height_m`, the glass `panels`, the
`exterior_members` that cross the glass, the `frame_regions`, and the
`wall_returns` the plan and the executor must keep the head out of.

### `MastTargetPose`

A bounded mast target, never a simulator actuator command: `yaw_rad` in
`[-3.14, 3.14]`, `elevation_rad` in `[0.0, 1.57]`, and `extension_m` in
`[0.0, 6.0]`.

### `PaneTarget`

Everything needed to clean one pane: `geometry` as `PaneGeometry`, a
`cleaning_start_pose` and a `retracted_pose` as `MastTargetPose`.

### `VerticalPass`

One vertical stroke: `pass_index`, `start` and `end` as `PanePoint`. Consecutive
passes alternate direction.

### `CleaningPathPlan`

The planned pass over one pane.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `pane_id` | text | The pane the plan belongs to |
| `passes` | ordered `VerticalPass` list | The vertical strokes |
| `edge_or_rinse_path` | ordered `PanePoint` list, default empty | Closed edge and rinse perimeter |
| `coverage_ratio` | ratio in `[0.0, 1.0]` | Clipped brush-swath area over pane area |
| `path_within_pane` | boolean | Whether every point stayed inside the pane |

### `PaneCleaningResult`

The result of a finished pane: `pane_id`, `coverage_ratio`, `completed_passes`,
`edge_or_rinse_completed`, and `water_state`.

### `PausedPaneProgress`

The partial progress of a pane that paused before its result exists.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `pane_id` | text | The pane the progress belongs to |
| `completed_passes` | count, `>= 0` | Passes finished before the pause |
| `coverage_ratio` | ratio in `[0.0, 1.0]` | Approximate pane coverage so far; it is not a quality claim |
| `next_pass_index` | index, `>= 0` | The pass a resume starts at |
| `edge_or_rinse_completed` | boolean | Whether the closed edge and rinse path finished |

The cleaning workflow holds it in memory for the run; it is not a stored result
and does not survive a process restart. It is carried into the job summary at
the pause and into the job record when the attempt is evaluated.

### `WindowCleaningPathPlan`

The plan for one window face: `window_id`, the ordered `strokes`,
`top_sweep_count`, `planned_pane_coverage_ratio`,
`minimum_pane_coverage_ratio`, `reachable_lower_y_m`, and `path_within_window`.
The plan is produced only after every required frame region in the window's
geometry has passed the reach preflight; a region that cannot be reached fails
the plan instead of being dropped.

### `FrameRegionOutcome`

What one run did to one `FrameRegion`: `region_id`, `contact_region`,
`planned_strokes`, `credited_strokes`, `swept_fraction`, and `complete`.
`swept_fraction` is the union of the brush footprints that passed over the
member, clipped to its rectangle, divided by the member's area. `complete` is
true only when that union covers the member.

### `WindowCleaningResult`

What one whole-window run actually did. It carries the origin labels a run needs
before anyone may read a number from it as a measurement.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `window_id` | text, non-empty | The window the run belongs to |
| `executed_strokes` | count, `>= 0` | Strokes the executor attempted |
| `ticks` | count, `>= 0` | Simulation ticks the run consumed |
| `simulation_time_s` | seconds, `>= 0` | Simulation time the run consumed |
| `wall_time_s` | seconds, `>= 0` | Run duration, not a simulation quantity |
| `strokes` | ordered `WindowStrokeResult` list | One per attempted stroke, in attempt order |
| `reward_sequence` | ordered list of `0` or `1` | The reward window's score per attempt (invariant 12) |
| `pane_coverage_ratio` | ratio in `[0.0, 1.0]` | Credited fraction of the reachable glass |
| `breakdown` | `WindowPaneCoverageBreakdown` | Per-panel pane coverage, split by pane coverage band |
| `frame_regions` | ordered `FrameRegionOutcome` list | One outcome per derived frame region, in plan order |
| `frame_pass_complete` | boolean | True only when every `FrameRegionOutcome` is complete |
| `maximum_compression_m` | metres, `>= 0` | Worst engaged-set compression |
| `mean_compression_m` | metres, `>= 0` | Mean engaged-set compression |
| `contact_sample_count` | count, `>= 0` | Waypoints that reported an engaged tip |
| `maximum_base_speed_m_s` | metres per second, `>= 0` | Fastest chassis motion during the pass |
| `minimum_measured_support_load_n` | newtons, `>= 0` | Lowest measured support load |
| `maximum_measured_support_load_n` | newtons, `>= 0` | Highest measured support load |
| `support_input_source` | text, non-empty | Where the support decision's input came from |
| `contact_input_source` | `ContactInputSource` | The channel that bounded contact |
| `pane_surface_source` | `PaneSurfaceSource` | Where the pane surface estimate came from |
| `tool_pose_source` | `ToolPoseSource` | Where the carrier pose the press read came from |

`contact_input_source` names `carrier_clearance` for a run bounded on geometry
([ADR 06](ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
`pane_surface_source` names `declared_job_specification` for a run bounded
against the declared window and `reconstructed_depth` once the pane surface
comes from perception. `tool_pose_source` names `brush_pose_channel` when the
loop closed on the optical estimate. A run without the channel records
`simulator_carrier_oracle_truth` instead, and that fallback is oracle truth, as
ADR 06's credit row says. The compression fields are the engaged-set reading
that locates contact; they never drive the press and never credit.

### `WindowStrokeResult`

One attempted stroke, judged on its own waypoints.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `stroke_index` | index, `>= 0` | The planned stroke this attempt ran |
| `phase` | `CleaningStrokePhase` | The planned stroke's phase |
| `contact_region` | `CleaningStrokeRegion` | The pane surface or frame member the stroke was bounded against |
| `waypoints` | ordered `WindowWaypointResult` list | Every waypoint attempted, in stroke order |
| `attempted_waypoint_count` | count, `>= 0` | Waypoints the executor tried |
| `accepted_waypoint_count` | count, `>= 0` | Waypoints whose pose was held without a refusal |
| `contact_waypoint_count` | count, `>= 0` | Accepted waypoints that reported an engaged tip |
| `minimum_held_compression_m`, `maximum_held_compression_m` | metres, or none | The range of `bristle_length_m - carrier_gap_m` over the accepted waypoints |
| `first_refused_waypoint_index` | index, or none | The first waypoint the executor refused |
| `failed_predicates` | `StrokePredicate` list | The gating predicates the stroke did not meet; empty when credited |
| `credited` | boolean | Every gating predicate holds; `ON_PLAN` reports and does not gate |
| `credited_pane_coverage_ratio` | ratio in `[0.0, 1.0]` | Fraction of the planned stroke's footprint its credited segments swept |
| `segments` | ordered `CreditedSegment` list | The swept segments the stroke credited: two carrier points and the engaged width between them |

### `WindowWaypointResult`

What the executor measured at one waypoint. It is the run's own measurement,
not a restatement of the plan it was given.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `stroke_index`, `waypoint_index` | index, `>= 0` | Which stroke and which of its waypoints |
| `planned` | `PanePoint` | The planned carrier contact point |
| `simulation_time_s` | seconds, `>= 0` | When the waypoint was measured |
| `commanded_pose` | `MastJointPose`, or none | The last yaw, elevation, and extension commanded |
| `carrier_point` | `PanePoint`, or none | The carrier's closest point to the pane, projected onto it |
| `carrier_gap_m` | metres, or none | That point's clearance to the region's pane surface |
| `held_compression_m` | metres, or none | `bristle_length_m - carrier_gap_m`, clipped at zero |
| `engaged_width_m` | metres, `>= 0` | `2√(2Rδ)` at the held compression |
| `in_plane_error_m` | metres, or none | Carrier point to planned point, in the pane plane |
| `engaged_tip_count` | count, `>= 0` | Tufts carrying compression; localises, never credits |
| `tuft_compression_m` | metres, or none | The simulated engaged-set compression; localises, never credits |
| `effort_residual` | map of actuator to newtons or newton-metres | Joint effort minus the free-space baseline at the same waypoint |
| `head_speed_m_s` | metres per second, or none | The head's speed when the waypoint was measured |
| `pose_channel_state` | `ChannelState`, or none | The optical channel state when the waypoint was measured |
| `measured_deflection_m` | metres, or none | The channel's measured tip deflection at that waypoint |
| `accepted` | boolean | The pose was held without a refusal |
| `refusal` | `WaypointRefusal`, or none | Why the waypoint was not accepted |

### `MastJointPose`

One commanded mast pose: `yaw_rad`, `elevation_rad`, and `extension_m`.

### The brush pose channel

One exposure of the elevated camera through the direction it actually has. It
is the position and shape source the loop closes on while it is available; the
simulator's carrier pose is the recorded fallback. The orientation in the
estimate is the head inertial unit's input, not a camera measurement. The
measurement arrangement is [hardware's](../../../hardware/brush-pose.md), and
the estimator is this feature's.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `rig_revision` | text, non-empty | The calibration the estimate was read through |
| `channel_state` | `ChannelState` | Whether the estimate may be spent |
| `reason` | `BrushPoseRefusalReason`, or none | Why an unavailable estimate is not usable |
| `captured_at_s`, `age_s` | seconds, `>= 0` | Mid-exposure time and its age when the estimate was made |
| `head_origin_robot_m` | metres in the robot frame | The head's measured position |
| `head_orientation_wxyz` | unit w-first quaternion | The head frame in the robot frame, from the head inertial unit and kinematics |
| `face_direction_robot`, `lateral_direction_robot` | unit vectors | The head's `+x` and `+y`, from the same orientation input |
| `station_offsets_robot_m` | one 3-vector per section marker | The measured shape at each section exit |
| `tip_deflection_robot_m` | metres in the robot frame | The head origin minus the rigid tip |
| `position_error_bound_m` | metres, `>= 0` | The gap bound the optical solve claims |
| `orientation_error_bound_deg` | degrees, `>= 0` | The inertial unit's orientation bound, carried with the input |
| `residual_m` | metres, `>= 0` | The translation solve's reprojection error |
| `source_set` | `BrushPoseSource` list | What contributed; the orientation input is named separately from the optical sources |

An `AVAILABLE` estimate is complete and carries no reason. An unavailable one
carries a reason and no measurement at all, so a consumer cannot spend a
remembered value as if it were current.

### The plan view

`plan_review_boxes` in
`src/robot_cleaner/policy/features/cleaning/window/presentation.py` turns a plan
into the boxes a 3D review window draws. Each stroke is one `ReviewBox`
on its region's face: the depth is the glass depth plus the region's
`proud_of_glass_m`, the long axis is the stroke, and the colour is the stroke's
phase. The reward window — the first five uncredited strokes from the frontier —
is drawn opaque, the rest of the uncredited plan at `0.45`, and a credited
stroke at `0.20`, so a stroke leaving the window is visible without reading the
result. The drawn box is a review line, not the brush swath: the swath is the
engaged width at the held compression, which the stroke result carries.

`plan_window_pass` in `.../window/review.py` is how both entry points plan: the
same reachable floor and head, the same top-frame decision, and the same
diagnostic cut, so the plan a review draws is the plan the executor runs.

## Enums

### `PaneCleaningPhase`

`IDLE`, `STABILIZING`, `ALIGNING`, `ENABLING_WATER`, `CLEANING`,
`DISABLING_WATER`, `RETRACTING`, `PAUSED`, `ABORTED`, `FAULTED`, `E_STOPPED`,
`COMPLETED`. Owned by
`src/robot_cleaner/policy/features/cleaning/pane_cleaning.py`.

The phase is a task-level value and is deliberately separate from the runtime's
`WorkflowState` and `PhysicalMode`.

### `WaterState`

`AVAILABLE`, `LOW`, `UNAVAILABLE`. It describes whether water is available, not
whether the valve is commanded open.

### `CleaningStrokeRegion`

`FRAME_TOP`, `FRAME_BOTTOM`, `FRAME_STILE`, `FRAME_MULLION`,
`FRAME_TRANSOM`, `REVEAL`, `LINTEL`, `GLASS`. The scene-derived set is the
plastic members: `FRAME_TOP`, `FRAME_BOTTOM`, `FRAME_STILE`, `FRAME_MULLION`,
and `FRAME_TRANSOM`. `REVEAL` and `LINTEL` are wall returns and are not
derived; `GLASS` is the pane-coverage class.

### `StrokePredicate`

The five conditions a stroke records. Every one but `ON_PLAN` gates credit.

| Value | Holds when |
| --- | --- |
| `CARRIED` | Every accepted waypoint held a carrier gap inside the accepted compression range and reported an engaged tip |
| `CONTINUOUS` | No waypoint between the first and the last was refused |
| `ON_PLAN` | Every accepted waypoint's swept footprint stayed inside the stroke's planned corridor; it reports the distance from the planned footprint and does not gate credit |
| `SEATED` | Every accepted waypoint carries a contact load on the effort residual and the head has settled |
| `COMPLETE` | The stroke's last waypoint was accepted |

### `WaypointRefusal`

`OUTSIDE_JOINT_TRAVEL`, `OUTSIDE_STROKE_ENVELOPE`, `MECHANISM_REJECTED`,
`CARRIER_CLEARANCE_BOUND`, `WALL_RETURN_CONTACT`,
`BRUSH_POSE_CHANNEL_UNAVAILABLE`. A refused waypoint is recorded and the stroke
continues; a refusal is a property of the plan at that pose, not an exception.
A required optical channel that is not `AVAILABLE` refuses before any further
press.

### `ContactInputSource`, `PaneSurfaceSource`, `ToolPoseSource`

`carrier_clearance`; `declared_job_specification` or `reconstructed_depth`;
`brush_pose_channel`, `head_camera`, or `simulator_carrier_oracle_truth`.

### `BrushPoseRefusalReason`, `BrushPoseSource`

`MISSING_MARKER`, `MARKER_IDENTITY_MISMATCH`, `STALE_MEASUREMENT`,
`OVER_BOUND`, `UNDER_CONSTRAINED`, `DEGENERATE_GEOMETRY`, `INVALID_CAPTURE`;
`SECTION_MARKERS`, `CARRIER_CONSTELLATION`, `JOINT_FEEDBACK`.

## Invariants

1. Pane coordinates are metres in the pane-local frame, and a plan whose points
   leave pane bounds sets `path_within_pane` to false.
2. Pane coverage is computed from the clipped brush swaths, and a plan below the
   configured minimum pane coverage ratio is refused before any actuator command
   is sent.
3. A mast target stays inside the declared yaw, elevation, and extension bounds,
   and inside the current stability envelope's maxima.
4. `cleaning_start_pose` and `retracted_pose` are the only poses the planner
   needs; every intermediate pose is derived from a `PanePoint` and the target.
5. A completed result exists only in the `COMPLETED` phase. A pause records
   `PausedPaneProgress`, not a result; reading the result earlier is refused.
6. `completed_passes` equals the number of passes in the plan, and
   `edge_or_rinse_completed` is true only when every perimeter point ran.
7. An exterior member splits the path around it. An internal or printed grid
   does not, because it is behind the glass and does not stand in the brush's
   way.
8. A run's contact bound is the carrier's clearance to the estimated pane
   surface, and the carrier never comes closer than
   `minimum_carrier_clearance_m`. An engaged-set compression reading locates
   the contact for credit and is never the input that stops the press.
9. A result carries `contact_input_source` and `pane_surface_source`, and a run
   bounded against a declared pane surface is not reported as a measured
   contact.
10. A window has at least one window face. `window_id` identifies the window and
    a `window_face_id` names the window face; the pane identifier prefix is not
    a window identifier.
11. Pane coverage is credited per stroke: a swept segment joins two consecutive
    accepted waypoints of the same stroke whose held compression is inside the
    accepted range, it is clipped to the planned stroke's footprint, and an
    isolated waypoint credits nothing. No segment joins two strokes.
12. The reward window scores each attempt. Strokes are numbered in plan order,
    the frontier is the lowest stroke not yet credited, and the window is the
    first five uncredited strokes from it. An attempt scores `1` when its stroke
    was uncredited and inside the window and the attempt was credited;
    otherwise it scores `0`. A zero says the attempt was outside the window or
    failed; it is not a verdict on the stroke
    ([the cleaning pass plan](../../../../plans/nov-01/cleaning-pass.plan.md#the-reward-model)).
13. Every derived frame region is required. A run's `frame_pass_complete` is
    true only when every `FrameRegionOutcome` is complete, so a run with
    credited glass and an uncredited frame region is not a completed pass
    ([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).
14. A run whose waypoints closed on the optical channel records
    `brush_pose_channel`; the simulator's carrier pose is recorded only as the
    fallback. A run never reports a measurement it did not spend.
15. With a required channel, a waypoint is refused
    `BRUSH_POSE_CHANNEL_UNAVAILABLE` before any further press when the channel
    is not `AVAILABLE`. The carried offset is a correction, not a measurement,
    so it cannot stand in for a lost channel.
