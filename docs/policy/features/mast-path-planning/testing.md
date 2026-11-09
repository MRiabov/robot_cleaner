# Mast path planning testing

## E2E

### The stowed mast reaches the first cleaning waypoint

`tests/mujoco/policy/features/mast_path_planning/test_seed_801_approach.py::test_the_stowed_mast_reaches_the_first_waypoint`

Seed `801`, profile `dublin-operable-windows`, window
`house.window.front.centre-east`. Prepare the support, read the measured pose,
plan the top-frame pass, and ask for a path from the measured pose to the first
waypoint's pose.

Then a path exists, every node is outside every wall return's clearance, the
head touches no wall return while the path executes, and the plan view and the
session log carry the path, its cost, and its minimum clearance.

The test also asserts that the same target reached by one mast pose actuator
command, without the path, does touch the lintel. That is what distinguishes a
search from a lucky constant.

### A blocked goal is refused by name

`...::test_a_target_behind_the_house_wall_is_refused`

Seed `801`, a target on the far side of the front elevation. Then the decision
carries `NO_PATH`, `path` is absent, and `blocking_scene_object_ids` names the
wall volume.

### A violated clearance retreats before it advances

`...::test_a_pose_inside_the_reveal_clearance_retreats_first`

Place the measured pose inside the reveal's clearance. Ask for a retreat to a
pane target. Then `retreat` is true, the second node's minimum clearance is
strictly greater than the first's, and no node reduces it below the node before
it.

## Integration

### A body's clearance is exact

`tests/general/policy/features/mast_path_planning/test_mast_path_geometry.py`

Two boxes at a known gap, the same pair with a class clearance, a body inside
the clearance, a body swallowed by a volume, a diagonal corner gap, and a
rotated volume. Then each returns the distance a reader can compute by hand,
and the containment case is negative rather than clamped to zero.

### The mast's bodies follow the pose

`tests/general/simulation/hardware_definition/test_mast_bodies.py`

At several yaw, elevation, and extension poses: the boom spans the pivot to the
boom top, the extension fills the boom top to the head's origin, the tip
envelope's forward face lands on the brush face standoff, and the brush point
lies inside the tip envelope. Then the bodies are the measured mechanism's, not
a second description of it.

`tests/mujoco/policy/features/mast_path_planning/test_mast_bodies.py` runs the
same placement on the seed `801` stowed pose. The measured mean tip lies inside
the tip envelope, and the rigid head box sits within `0.05 m` of the measured
head, which is the joint description's bend at that pose rather than an
independent shape.

### The tips' exemption is tested per body

`.../test_mast_path_planner.py::test_a_tips_exempt_volume_lets_the_brush_face_touch_it`

A volume at the goal that carries `tips_exempt`. The tip body passes through
it; the same volume without the exemption refuses the goal. The tips may touch
the pane, and the rigid body may not.

### A path bends around a volume

`tests/general/policy/features/mast_path_planning/test_mast_path_planner.py::test_a_path_bends_around_a_volume`

Two poses on either side of one box in the volume set. Then every node is
outside the box's clearance and the path's joint cost is at least the direct
cost.

### The cheaper of two routes wins

`.../test_mast_path_planner.py::test_the_same_request_returns_the_same_path`

Two admissible routes around one volume, with different joint cost. Then the
returned `joint_cost` is the smaller of the two.

### A target outside the axis travel is refused

`.../test_mast_path_models.py::test_an_unordered_axis_limit_is_refused`

Then `refusal` is `OUTSIDE_AXIS_LIMITS` and no path is returned.

### No volumes plans through nothing and says so

`.../test_mast_path_models.py::test_a_clear_path_and_a_retreat_both_build`

An empty volume set. Then the direct path is returned and `keep_out_source` is
still recorded, with the request's time, and the caller can report
`KEEP_OUT_UNKNOWN`. The planner does not refuse a set it cannot read, because
the mast guardrail's `MG-019` already makes the empty set a no-op.

### A target above the height ceiling is refused

`.../test_mast_path_planner.py::test_a_target_above_the_ceiling_is_refused`

A volume set with `highest_window_top_m` and a target `0.5 m` above it. Then
`refusal` is `GOAL_ABOVE_CEILING` and no path is returned.

### The same request returns the same path

`.../test_mast_path_planner.py::test_the_same_request_returns_the_same_path`

The same request twice. Then the node tuples are equal, because the open set is
ordered by cost and then by pose, not by insertion.
