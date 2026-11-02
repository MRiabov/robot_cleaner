# Backyard data models

## Models

### `BackyardAccessPoint`

One structural rear access.

| Field | Unit | Meaning |
| --- | --- | --- |
| `access_id` | — | the access |
| `side` | — | `WEST` or `EAST` |
| `protection` | — | `GATED` or `OPEN` |
| `passage_id` | — | the passage scene object |
| `route_id` | — | the route through it |
| `gate_id` | — | the opening panel, present exactly when the access is gated |

Invariants: one access per side; a gated access names one panel and an open
access names none; the passage and the route exist in the scene.

### `ResidentialAccessRoute`

One chassis corridor and its recorded outcome.

| Field | Unit | Meaning |
| --- | --- | --- |
| `route_id` | — | the corridor |
| `start_spawn_candidate_id` | — | the qualified spawn it starts from |
| `points` | metres | the centreline, at least two points |
| `approach_window_ids` | — | the windows it can serve |
| `safe_completion_pose_included` | — | whether the safe pose is on it |
| `minimum_clearance_m` | metres | the narrowest measured clearance |
| `mode` | — | `FORWARD`, `REVERSE_ONLY`, `NO_TURNAROUND`, `BLOCKED` |
| `reason` | — | `VALID`, `NARROW_PASSAGE`, `NO_TURNAROUND`, `OBSTACLE_BLOCKED`, `SPLIT_LEVEL_BLOCKED`, `NO_VALID_BASE` |
| `executable` | — | whether the robot may drive it |

Invariants: a blocked route is never executable; an executable route carries
`VALID`, `NARROW_PASSAGE`, or `NO_TURNAROUND`; consecutive points are never
identical; the start is a qualified spawn.

### `ResidentialAccessPlan`

The whole access contract: `contract_revision`, `robot_revision`,
`spawn_candidates`, `default_spawn_candidate_id`, `routes`, and at most two
`backyard_accesses`.

Invariants: one default, and it is qualified; every route starts at a qualified
spawn; route ids are unique; no side appears twice.

### Rear objects as `SceneObject`

Rear structures, utilities, and exclusions are `SceneObject` entries with a
stable id, one interaction role, and one geometry form:

| Semantic id | Type | Role |
| --- | --- | --- |
| `garden.rear-ground` | `LAWN` | `STATIC_COLLIDABLE` region |
| `garden.deck` | `PATIO` | `STATIC_COLLIDABLE` structure |
| `rear.shed`, `rear.greenhouse`, `garden.pergola` | `SHED`, `GREENHOUSE`, `PERGOLA` | `STATIC_COLLIDABLE` |
| `garden.raised-bed.<n>` and its walls | `RAISED_BED` | `STATIC_COLLIDABLE` |
| `garden.clothesline`, `garden.storage`, `garden.compost` | `CLOTHESLINE`, `STORAGE`, `COMPOST` | static, or dynamic when loose |
| `rear.utility`, `rear.utility.tap`, `rear.utility.hose-source-anchor` | `UTILITY`, `WATER_SOURCE` | `STATIC_COLLIDABLE` |
| `garden.water-exclusion` and its edges | `WATER_EXCLUSION` | protected, collidable |
| rear lot-edge panels and posts | `FENCE` | `STATIC_COLLIDABLE` |

### `water_exclusion_no_go`

A function, not a data model: it turns a water feature's scene object into one
`Polygon2D` refused region, which the plan adds to `no_go_regions`.

## Enums

`BackyardAccessSide` — `WEST`, `EAST`.

`BackyardAccessProtection` — `GATED`, `OPEN`.

`AccessRouteMode` — `FORWARD`, `REVERSE_ONLY`, `NO_TURNAROUND`, `BLOCKED`.

`AccessRouteReason` — `VALID`, `NARROW_PASSAGE`, `NO_TURNAROUND`,
`OBSTACLE_BLOCKED`, `SPLIT_LEVEL_BLOCKED`, `NO_VALID_BASE`.

`SceneObjectKind` values owned here: `PATIO`, `SHED`, `GREENHOUSE`, `PERGOLA`,
`RAISED_BED`, `CLOTHESLINE`, `STORAGE`, `COMPOST`, `UTILITY`, `WATER_SOURCE`,
`WATER_EXCLUSION`, `FENCE`.

## Invariants

- A rear access names a passage that exists, and a gated one names its panel.
- `garden.rear-ground` runs from the fixed rear frontage line to the rear lot
  inset, so the sampled rear-garden depth is visible ground.
- The protected water exclusion stands in clear ground: no part of it, including
  its physical edges, intersects a standing rear structure.
- The storage box starts one dress clearance behind the shed's rear wall instead
  of at a fixed rear-ground offset that ran through it.
- A refused region comes from a physical scene object, never from a tag alone.
- The recorded passage clearance equals the measured clearance beside every
  protruding member.
- A rear route always ends in a retreat or a declared no-turnaround recovery.
