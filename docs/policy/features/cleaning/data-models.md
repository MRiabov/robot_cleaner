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

### `WindowCleaningResult`

What one whole-window run actually did. It carries the origin labels a run needs
before anyone may read a number from it as a measurement.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `window_id` | text, non-empty | The window the run belongs to |
| `executed_strokes` | count, `>= 0` | Strokes the executor attempted |
| `ticks` | count, `>= 0` | Simulation ticks the run consumed |
| `wall_time_s` | seconds, `>= 0` | Run duration, not a simulation quantity |
| `contact_points` | ordered `PanePoint` list | Where contact was localised |
| `pane_coverage_ratio` | ratio in `[0.0, 1.0]` | Swept fraction of the planned pane |
| `breakdown` | `WindowPaneCoverageBreakdown` | Per-panel pane coverage, split by pane coverage band |
| `maximum_compression_m` | metres, `>= 0` | Worst engaged-set compression |
| `mean_compression_m` | metres, `>= 0` | Mean engaged-set compression |
| `contact_sample_count` | count, `>= 0` | Contact localisations credited |
| `maximum_base_speed_m_s` | metres per second, `>= 0` | Fastest chassis motion during the pass |
| `minimum_measured_support_load_n` | newtons, `>= 0` | Lowest measured support load |
| `maximum_measured_support_load_n` | newtons, `>= 0` | Highest measured support load |
| `support_input_source` | text, non-empty | Where the support decision's input came from |
| `contact_input_source` | text, non-empty | The channel that bounded contact |
| `pane_surface_source` | text, non-empty | Where the pane surface estimate came from |

`contact_input_source` names `carrier_clearance` for a run bounded on geometry
([ADR 06](ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)).
`pane_surface_source` names `declared_job_specification` for a run bounded
against the declared window and `reconstructed_depth` once the pane surface
comes from perception. The compression fields are the engaged-set reading that
locates contact for credit; they never drive the press.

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
