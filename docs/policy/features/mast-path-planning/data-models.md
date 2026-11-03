# Mast path planning data models

## Models

A pose is a fixed-shape `numpy` array in `(yaw, elevation, extension)` order,
never a tuple: the search compares and integrates a layer of poses per step,
and an array is what that operation is written on
([general-architecture ADR 09](../../../general-architecture/ADR.md#09-numerical-work-runs-on-numpy-arrays)).

### `MastPathRequest`

One search.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `measured_pose` | `(float, float, float)` | rad, rad, m | the pose the joints report, and the first node of every path |
| `target_pose` | `(float, float, float)` | rad, rad, m | the pose the caller wants to reach |
| `keep_out` | `MastGuardrailKeepOutVolumeSet` | — | the map's volumes, with the clearance each carries |
| `axis_limits` | `(3, 2)` array | rad, rad, m | the travel of each axis, one row per axis as `(lower, upper)` |
| `target_inside_volume_ids` | tuple of string | — | the volumes the target pose itself puts a body inside, empty when the target is clear |
| `now_s` | float, `>= 0` | s | simulation time of the request |

`target_inside_volume_ids` is an input rather than something the planner
derives, because only the caller knows which body the target names and whether
the target is a cleaning contact or a free pose.

### `MastPathNode`

One pose on the path.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `pose` | `(float, float, float)` | rad, rad, m | yaw, elevation, extension |
| `minimum_clearance_m` | float | m | the smallest clearance any body keeps at this pose; negative when inside |
| `nearest_scene_object_id` | string or absent | — | the volume that owns that clearance |

### `MastPath`

The result of a successful search.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `nodes` | tuple of `MastPathNode` | — | from the measured pose to the target, in execution order |
| `joint_cost` | float, `>= 0` | rad, rad, m summed | the sum of the per-axis absolute moves along the path |
| `minimum_clearance_m` | float | m | the smallest clearance on the whole path |
| `retreat` | bool | — | whether the search was an escape from a violated clearance |
| `keep_out_source` | `SCENE` or `ESTIMATED_MAP` | — | where the volume set came from |

### `MastPathDecision`

The planner's answer for one request.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `path` | `MastPath` or absent | — | the path, when one exists |
| `refusal` | `MastPathRefusal` or absent | — | why no path exists |
| `blocking_scene_object_ids` | tuple of string | — | the volumes that stood in the way |
| `requested_at_s` | float, `>= 0` | s | simulation time of the request |
| `expanded_nodes` | int, `>= 0` | — | how many poses the search opened, for the cost report |

Exactly one of `path` and `refusal` is present.

## Enums

### `MastPathRefusal`

`NO_PATH`, `GOAL_UNREACHABLE`, `GOAL_INSIDE_VOLUME`, `OUTSIDE_AXIS_LIMITS`,
`GOAL_ABOVE_CEILING`, `NO_TARGET`. `NO_PATH` is a blocked goal the search
explored and could not reach. `GOAL_UNREACHABLE` is a target the kinematics
cannot place a brush on. `GOAL_INSIDE_VOLUME` is a target that asks the boom or
the head to sit inside a volume. `OUTSIDE_AXIS_LIMITS` is a request or a node
outside the declared travel.

## Invariants

- The first node is the measured pose, unchanged, even when it is inside a
  clearance. The path never begins somewhere the machine is not.
- The last node is the target pose, or the path is refused.
- When the first node is outside every volume's clearance, every node is
  outside every volume's clearance.
- When the first node is inside a clearance, `retreat` is true, the second node
  strictly increases the minimum clearance, and no node has a smaller minimum
  clearance than the node before it.
- Every node keeps every body below the mast guardrail height ceiling.
- When the first node is above that ceiling, the second node is lower and no
  later node rises above the node before it.
- The planner carries the mast guardrail keep-out volume set; it never builds a
  volume, a clearance, or a scene-object name of its own.
- All times are simulation time. Wall-clock time is never read.
- No data model carries an untyped dictionary.
