# Mast guardrail testing

The end-to-end and integration tests for the mast guardrail. Unit tests live
beside the code. A test whose heading says planned does not exist yet; it names
the module it will live in.

## E2E

### MG-007: the manual top-frame drag slides instead of jamming

Planned at
`tests/mujoco/runtime/features/mast_guardrail/test_manual_guard.py::test_a_held_key_cannot_overpress_the_top_rail`.

#### Setup

Seed `801`, `house.window.front.centre-east`, the planned working position, the
support prepared, and the brush driven to the east end of the top rail with `W`,
`A`, and `Space`.

#### Exercise

Hold `W` into the rail, then hold `A` along it for six seconds.

#### Verify

The deepest tuft stays inside `0.012 m`, the total contact force stays inside
`20 N`, the extension effort never sits at its `80 N` ceiling, `A` still moves
the brush along the rail, and the readout names `PRESS_SOFT`.

#### Mocked

Nothing. The scene, the mechanism, and the measurement are real in the
simulator.

### MG-003 and MG-005: a held key stops at a general wall and a window return

Planned at
`tests/mujoco/runtime/features/mast_guardrail/test_manual_guard.py::test_a_held_key_stops_at_the_wall_and_the_reveal`.

#### Setup

The same working position, with the approach toward a general wall and then
toward the west reveal.

#### Exercise

Hold a key toward each face.

#### Verify

No contact sensor fires. The head stops at `0.10 m` from the general-wall face
and `0.010 m` from the reveal face. `KEEP_OUT` names the scene object. A lateral
move along the face still moves.

#### Mocked

Nothing.

### MG-006: a cleaning pass stays inside the guard

Planned at
`tests/mujoco/runtime/features/mast_guardrail/test_window_guard.py::test_a_window_pass_has_no_non_target_contact`.

#### Setup

The seed `801` whole-window case, a `WORKABLE` window face, the planned frame
and glass strokes.

#### Exercise

Run the pass.

#### Verify

No stroke touches a wall return or any other non-target scene object. The press
holds inside the accepted compression range. The guard reports no hard bound and
no property contact.

#### Mocked

Nothing.

## Integration

### MG-002: both operators meet the same clamp

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_the_same_pose_and_step_return_the_same_decision`.

#### Setup

One `MastGuard`, one `MastGuardObservation` with a fixed measured pose, applied
pose, per-axis head step, and a load above the soft bound.

#### Exercise

Evaluate the same guard input twice, once with the human operator's mast
velocity command and once with the autonomous operator's mast pose command.

#### Verify

The held axes and the allowed applied pose are identical. Only the authority
label the caller carries differs.

#### Mocked

The guard input is a typed data model; no scene is built.

### MG-008: the hard bound raises the fault

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_the_hard_bound_holds_and_reports_press_hard`.

#### Setup

A load above `20 N` and a step toward the contact.

#### Exercise

Evaluate the guard input.

#### Verify

`PRESS_HARD` is reported, every axis whose step increases the load is held, and
the runtime maps the report to `BRUSH_CONTACT_FORCE_LIMIT`.

#### Mocked

The runtime adapter is a fake; the guard is the real module.

### MG-009: a missing channel does not press

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_a_missing_load_channel_holds_the_into_pane_step`.

#### Setup

A `MastPressObservation` with `valid=False` and a step toward a contact.

#### Exercise

Evaluate the guard input.

#### Verify

`CHANNEL_UNAVAILABLE` is reported, the into-pane step is held, the away step is
allowed, and the runtime refuses the next mast actuator command with the
missing or stale safety-input reason.

#### Mocked

The guard input and the runtime adapter are fakes.

### MG-010: a held axis is re-based onto the measurement

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_a_held_axis_equals_the_measured_joint`.

#### Setup

A measured pose and an applied pose with a lead on the extension axis, and a
load above the soft bound.

#### Exercise

Evaluate the decision.

#### Verify

The held extension axis in `allowed_applied_pose` equals the measured extension,
and no lead is left in the guard.

#### Mocked

The guard input is a typed data model.

### MG-014: the guard cost is bounded and reported with the step cost

Planned at
`tests/mujoco/runtime/features/mast_guardrail/test_mast_guard_cost.py::test_the_guard_step_cost_is_bounded`.

#### Setup

The seed `801` scene and a precomputed `MastKeepOutSet`.

#### Exercise

Evaluate the guard on a representative step and count the volume tests and the
wall time.

#### Verify

The guard does not walk the scene graph, the volume tests are bounded by the
broad phase and the eight axis subsets, the loop allocates nothing, and the
wall time is reported beside the step p50 and p95.

#### Mocked

Nothing.

### MG-017: two axes cannot combine into a wall

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_a_combined_step_cannot_enter_a_volume`.

#### Setup

A measured pose, two per-axis bodies that each clear a volume, and a combined
step that enters it.

#### Exercise

Evaluate the guard.

#### Verify

The applied subset keeps the minimum clearance, the axis whose contribution
enters is held, and the applied pose is a measured/applied subset on every axis.

#### Mocked

The guard input is a typed data model; no scene is built.

### MG-018: an already-inside pose may only move out

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_an_inside_pose_passes_only_an_escaping_step`.

#### Setup

A measured pose inside a volume's clearance.

#### Exercise

Evaluate a step deeper and a step toward the face.

#### Verify

Only an admissible escape is applied, no volume's clearance is reduced, and the
executing layer commands the escape before it re-observes. With no admissible
subset, every axis holds and the blocking scene objects are reported.

#### Mocked

The guard input is a typed data model.

### MG-019: an empty keep-out set holds every axis

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_an_empty_keep_out_set_holds_every_axis`.

#### Setup

An empty `MastKeepOutSet` and a step on each axis.

#### Exercise

Evaluate the guard.

#### Verify

No axis moves, `CHANNEL_UNAVAILABLE` and `KEEP_OUT_UNKNOWN` are reported, and
the set is never reported as clear.

#### Mocked

The guard input is a typed data model.

### MG-020: a clamp stops the stroke

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_a_held_step_refuses_the_waypoint`.

#### Setup

A guard report that held an axis the executor's step needed, and a fake runtime
adapter.

#### Exercise

Run one executor tick.

#### Verify

The waypoint is refused rather than reported settled, the clamp is in the
cleaning result, and no further step is sent.

#### Mocked

The runtime adapter and the scene are fakes; the guard is the real module.

### MG-021: the soft press releases below the bound

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_the_soft_press_releases_with_hysteresis`.

#### Setup

An engaged soft press, then a load inside the release threshold, then a load
below it.

#### Exercise

Evaluate a toward step at each load.

#### Verify

The step stays held inside the threshold and is applied below it. `reset()`
clears the latch and the next evaluation starts free.

#### Mocked

The guard input is a typed data model.

### MG-012: the adapter names the non-target contact

Planned at
`tests/mujoco/runtime/features/mast_guardrail/test_property_contact.py::test_a_measured_contact_names_the_scene_object`.

#### Setup

The seed `801` scene and a head contact with `reveal.west`.

#### Exercise

Drive the head into the reveal with the keep-out set deliberately emptied.

#### Verify

The adapter records `PROPERTY_CONTACT` with `reveal.west`, the stroke is
refused, and the machine does not enter fault lockout. The guard report is not
the warning source.

#### Mocked

Nothing.

### MG-022: the policy observation carries the guard report

Planned at
`tests/general/runtime/features/mast_guardrail/test_mast_guard.py::test_the_policy_observation_carries_the_report`.

#### Setup

A clamped step and the control-loop policy observation binding at that step,
then the same step with no clamp.

#### Exercise

Build the policy observation at each step.

#### Verify

`measured_robot_state` carries the requested and allowed pose, the guard status,
the held axes, the reasons, the named scene object, the measured press, and the
bound. The unclamped step carries `FREE`; a policy observation with no report
reads `UNKNOWN`, not `FREE`. Clearing the report and rebuilding the policy
observation does not change the applied pose.

#### Mocked

The adapter is a fake; the guard and the policy observation binding are real.
