# Mast path planning requirements

## Outcome

Every mast move between two poses is planned on the estimated map, so the path
that reaches a target is a path that avoids what the map holds.

## Requirements

| # | Requirement |
| --- | --- |
| `MP-001` | A mast path is planned on the estimated map from the measured mast pose to the target pose. The planner reads the mast guardrail keep-out volume set and the clearances its volumes carry; it defines neither. |
| `MP-002` | The moving bodies are the boom, the rigid head, and the full bristle tip envelope, at each candidate pose. A path that brings any of them inside a volume's clearance is not a path. |
| `MP-003` | The search is resolution-complete over `yaw`, `elevation`, and `extension`: a goal is refused only when no admissible pose sequence reaches it at the declared resolution. A refusal is never an approximation of a blocked goal. |
| `MP-004` | A mast path is an ordered sequence of mast poses, each inside the axis limits and inside the stroke envelope the caller named. The planner publishes no velocity and no actuator command; the adapter executes the sequence one tick at a time. |
| `MP-005` | A refusal names its reason and the scene objects that block it, so the readout can say what stood in the way rather than that nothing happened. |
| `MP-006` | When the measured pose is inside a volume's clearance, the first admissible leg strictly increases the minimum clearance, and no later pose reduces it below the pose before it. The retreat is a mast path whose objective is clearance, not the target. |
| `MP-007` | When the executed path diverges from the measurement, the caller re-plans from the measured pose. A stale path is never resumed. |
| `MP-008` | The planned path, its cost, and the minimum clearance it keeps appear in the plan view and the session log. |
| `MP-009` | Planning runs on request, at entry, at a retreat, at a reposition, and after a divergence. It never runs per tick, and its cost is measured and reported with the change. |
| `MP-010` | A mast guardrail keep-out volume set with no volumes is not free space and is not a refusal: the planner plans against nothing, returns the path, and reports `KEEP_OUT_UNKNOWN`, mirroring `MG-019` of the mast guardrail. |
| `MP-011` | The planner reads no wall clock. Every time it carries is simulation time. |
| `MP-012` | Every node keeps the boom, the rigid head, and the tips below the mast guardrail height ceiling: `highest_window_top_m` from the volume set plus `height_ceiling_margin_m`. A target above it is refused with `GOAL_ABOVE_CEILING`. When the measured pose is already above it, the first leg descends and no later pose rises above the pose before it. |

## Acceptance

### The stowed mast reaches the first waypoint

- Given seed `801`, the profile `dublin-operable-windows`, the window
  `house.window.front.centre-east`, the measured pose after the support cycle,
  and the first waypoint of the top-frame pass.
- When the cleaning executor asks for a mast path.
- Then a path exists, it reaches the first waypoint, no pose on it touches a
  wall return, and the run records the path and its minimum clearance.
- And the same request without the plan fails on the old constant pose, so the
  test proves the search rather than the geometry.

### A blocked goal is refused, not approximated

- Given a target behind the house wall and a volume set that holds it.
- When the planner searches.
- Then it refuses with `NO_PATH`, names the wall, and returns no path.

### A pose inside a clearance retreats before it advances

- Given a measured pose inside the reveal's clearance and a target on the pane.
- When the planner searches.
- Then the first leg increases the minimum clearance, and the minimum clearance
  never decreases along the path.

### A divergent execution re-plans

- Given a planned path, and a measured pose that a mast guardrail clamp has
  moved off it.
- When the executor asks again.
- Then the new path starts at the measured pose and does not resume the old one.

## Out of scope

- The per-tick clamp and the press bound: those are the mast guardrail.
- The stroke plan, the credit rules, and the wall-return witness: those are the
  cleaning feature.
- Where the estimated map comes from off the simulator. That stays the open
  item in the runtime todo.
- Chassis motion and the working-position search.
