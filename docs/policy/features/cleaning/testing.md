# Cleaning testing

The end-to-end and integration tests for cleaning. Unit tests live beside the
code; the planner tests in
`tests/general/policy/features/cleaning/test_vertical_pass_planner.py` are not
listed here.

## Integration

These run `PaneCleaningWorkflow` against the real runtime controller, the real
stability evaluator, and a fixed-seed scene, in
`tests/general/policy/features/cleaning/test_pane_cleaning_workflow.py`.

### A rectangular pane and its frame complete with water only during cleaning

#### Setup

A fixed-seed pane with its frame and an allowed cleaning-start pose.

#### Exercise

Advance from `STABILIZING` to `COMPLETED`, one action at a time.

#### Verify

Water is on only in `CLEANING`, every path point is inside the pane or its
frame, pane coverage meets the minimum, the frame pass is complete, and the
result names the pane and that figure.

### Every plastic window member becomes a required frame region

`tests/environment_generation/policy/features/cleaning/test_window_frame_regions.py`

#### Setup

The fixed-seed `dublin-operable-windows` window
`house.window.front.centre-east`, whose frame stands `22.5 mm` proud of the
glass and whose reveal sits behind the frame front.

#### Exercise

Build the window target and plan the pass from one working position.

#### Verify

The target derives a `FrameRegion` for the top rail, the bottom rail, both
stiles, and both mullions, each with its own `proud_of_glass_m`; the lintel, the
reveal, and the sill yield no region because they are not plastic members. The
plan emits a `FRAME_PASS` stroke for every region above the reachable floor,
and the top pass carries the top rail's identifier. The bottom rail is below
the floor at this position and is recorded best-effort with no stroke. Every
region's stroke range lies inside that region's rectangle, and every frame
stroke is bounded at the region's depth rather than the glass depth
([ADR 09](ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort)).

#### Fail

A plan that contains only the top pass and the glass, or one that drops a
required region instead of refusing the face, fails the test.

### A required frame region out of reach refuses the window face

#### Setup

A window whose bottom rail the working position cannot seat on because the
projecting sill blocks the boom.

#### Exercise

Plan the pass.

#### Verify

Planning fails with `FRAME_REGION_UNREACHABLE` naming the region, and no plan is
produced. The glass is not cleaned alone.

#### Fail

A plan that omits the unreachable region and completes the pane coverage passes
fails the test.

### A non-workable window face is never planned

#### Setup

A window face whose `WindowFaceWorkability` result is `SKIP` with
`STANCE_UNSUPPORTED`.

#### Exercise

Hand the result to the cleaning executor.

#### Verify

No plan is produced, no mast actuator command is issued, and the result carries
the predicate's reason rather than a planning failure
([the workable window face decision](../../architecture.md#the-workable-window-face-decision)).

#### Fail

A plan produced from a position the predicate rejected fails the test.

### A refused assessment pauses, and a resume reauthorizes water

#### Setup

A started workflow, then a denied, stale, or out-of-envelope assessment.

#### Exercise

Advance once, resume, and advance until the next pass is due.

#### Verify

No mast actuator command reaches the adapter, water is off, the phase is
`PAUSED`, and the water is re-enabled only after the assessment passes.

### Injected faults reach their named safe outcomes

#### Setup

A pass with water on, and the faults injected one at a time.

#### Exercise

Inject contact loss, low water, a force transient, an actuator limit, an abort,
and an e-stop.

#### Verify

Contact loss and low water pause; a force transient and an actuator limit lock
out; an e-stop preempts. Water is off and the fault carries its simulation time.

### The plan view draws the run's plan

`tests/general/policy/features/cleaning/window/test_window_plan_view.py` and
`tests/mujoco/simulation/mujoco/test_review_boxes.py`

#### Setup

A planned whole-window pass, a window frame, and an empty review scene.

#### Exercise

Turn the plan into review boxes, credit strokes from the frontier, and append
the boxes to a MuJoCo view scene.

#### Verify

Every planned stroke is drawn once, the reward window is opaque and the rest of
the plan dimmer, a credited stroke leaves the window and the next uncredited one
joins it, each box sits on its region's face along the stroke's axis, and the
boxes reach the view scene while the compiled mechanism keeps its geometry
([manual verification](manual-verification.md#cases)).

### One glass stroke writes waypoints that read back

`tests/mujoco/policy/features/cleaning/test_window_stroke_record.py::test_one_glass_stroke_writes_a_carrier_record_that_reads_back`

#### Setup

The fixed-seed `dublin-operable-windows` scene, the MuJoCo backend at a
`0.40 m` stand-off, the real runtime controller, and one two-waypoint glass
stroke on the middle panel.

#### Exercise

Prepare the support, then execute the one-stroke plan.

#### Verify

The result round-trips through JSON unchanged, names `carrier_clearance`,
`declared_job_specification`, and `brush_pose_channel`, and carries one stroke
with both waypoints in order. Every waypoint records its carrier point, its gap,
its commanded pose, `AVAILABLE` for the optical channel, and a measured
deflection; every accepted one held the carrier at or above
`minimum_carrier_clearance_m` and carries an elevation effort residual.

#### Fail

A result that restates the plan instead of the carrier's measured pose, that
drops a waypoint, or that lets an accepted carrier inside the bound fails.

### The optical channel measures the built head and the loaded mast

`tests/mujoco/policy/features/cleaning/test_brush_pose_channel.py::test_the_channel_measures_the_built_head_and_the_loaded_mast`

#### Setup

The MuJoCo backend on the flat ground at a `3.0 m` extension and a `0.8 rad`
elevation, settled under its own weight.

#### Exercise

Read the optical channel's estimate and the simulator's own head pose.

#### Verify

The estimate is `AVAILABLE`; the head origin the channel reports, mapped into
the scene frame, is within `2 mm` of the body the simulator moved; the loaded
mast's measured deflection is reported within `20 mm` of the simulator's rigid
tip; and the channel's carrier sector agrees with the simulator's to `2 mm` and
one part in ten thousand of face direction.

#### Fail

An estimate that repeats the rigid pose, one that is unavailable under load, or
one whose channel state claims `AVAILABLE` without the measurement fails.

## E2E

Planned, in `tests/qualification/policy/test_pane_cleaning_pass.py`.

### A pass is measured from mast motion and brush contact

#### Setup

A frozen scene manifest, a qualified robot, and a pane in reach.

#### Exercise

Run the pass on the simulator backend with the brush in contact.

#### Verify

Yaw, elevation, and extension progress over many steps, the brush compresses and
recovers, and the pass ends with water off and the head retracted
([ARM-012](../../../prd.md#mast-and-reach)). Every pose is reached over many
ticks at the declared axis rate, never in one tick, and every credited contact
comes from a carrier held inside the accepted gap range, with the engaged width
reported beside the compression.

### The pass completes from each window face's working position

`tests/qualification/policy/test_pane_cleaning_pass.py::test_the_pass_completes_from_several_working_positions`
(planned; the test does not exist yet)

#### Setup

One window with at least three window faces — a front and two cheeks at `45`
degrees — and one working position per window face
([cleaning ADR 07](ADR.md#07-the-job-counts-windows-and-a-window-face-is-the-unit-of-a-working-position)).

#### Exercise

Plan and run each window face's pass from its own working position.

#### Verify

Each window face completes inside the same contact and pane coverage bounds, the
plan adapts reach, clearance, and strokes to the window face, and no constant is
tuned to one window face
([the working-position cost](../navigation/ADR.md#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)).

#### Fail

A pass that completes only on the window face the planner was tuned on fails.

### The carrier bounds the approach and the run names its contact origin

#### Setup

A frozen scene manifest, a qualified robot, and a pane surface declared by the
job specification.

#### Exercise

Run a pass on the simulator backend with the mast loaded.

#### Verify

The press stops on the carrier's clearance, the engaged-set compression stays
inside `0.002` to `0.020 m`, the carrier never comes closer than
`minimum_carrier_clearance_m`, and the result reports `carrier_clearance` and
`declared_job_specification` as its contact and pane surface origins.

#### Fail

A run that presses past the accepted compression range, that lets the carrier
reach the glass, or that presents an engaged-set reading as the bound that
stopped the press.

### A second pass over one bounded region stays inside the budget

#### Setup

A finished first pass and a model-backed abnormal-soiling request.

#### Exercise

Run one region's extra passes, then request the same region again.

#### Verify

The region is inside the pane, covers at most 25%, is the only active one, and
gets at most two passes; a third request is refused into a review
([CLN-008](../../../prd.md#cleaning)).

#### Fail

A region outside the pane, above the area limit, concurrent with another, or run
a third time fails the test.
