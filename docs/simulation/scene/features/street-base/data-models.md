# Street base data models

## Models

### Street members as `SceneObject`

Street base produces no new data model. Each member is a `SceneObject` with a
stable semantic id, one interaction role, and one geometry form:

| Semantic id | Type | Role | Geometry |
| --- | --- | --- | --- |
| `site.road` | `ROAD` | `KINEMATIC_VISUAL` | box region on the height map |
| `site.kerb`, `site.kerb.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | box member |
| `site.verge`, `site.verge.east` | `LAWN` | `STATIC_COLLIDABLE` | grass box region |
| `site.footpath`, `site.footpath.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | paving box region |
| `site.drain.frontage` | `DRAIN` | `STATIC_COLLIDABLE` | box member in the kerb line |
| `terrain.entrance-path` | `PATH` | `STATIC_COLLIDABLE` | entrance path region |
| `house.foundation.plinth` | `HOUSE` | `STATIC_COLLIDABLE` | foundation slab |

The road member carries its material and its ownership (`public`), and its box
top is the datum the frontage profile is measured from.

### `ResidentialSiteTopology`

Owned by [house structure](../house-structure/data-models.md) and consumed here
for the street widths (`road_width_m`, `footpath_width_m`, `verge_width_m`,
`kerb_width_m`), the lot origin, and `drive_variant` (`SINGLE`, `SHARED`,
`NONE`).

### `StreetContextVariant`

The reviewed street arrangement used by the neighbourhood context:
`DUBLIN_CLOSE`, `DUBLIN_DISTRIBUTOR`, `DUBLIN_INNER_URBAN`,
`DUBLIN_GREEN_EDGE`, `TRALEE_ESTATE_COURT`, `TRALEE_GREEN_EDGE`,
`TRALEE_BUNGALOW_ESTATE`, `TRALEE_TREE_AVENUE`.

## Enums

- `SceneObjectKind` values used here: `ROAD`, `FOOTPATH`, `DRAIN`, `PATH`,
  `LAWN`, `HOUSE`.
- `SurfaceMaterial` values used here: `TARMAC`, `PAVING`, `STONE`, `GRASS`,
  `CONCRETE`, `GRAVEL_COMPACT`.
- `InteractionRole`: `STATIC_COLLIDABLE` for the kerb, drain, footpath, and
  verge members; `KINEMATIC_VISUAL` for the road region, which the robot never
  drives on.

## Invariants

- The road top is the datum; nothing else in the scene defines a second one.
- Kerb, verge, and footpath widths come from the topology and are positive.
- A driveway crossing exists exactly when the topology names a drive.
- The road region is visual-only: leaving the lot onto the public road is
  refused by the navigation contract, so the road never needs collision.
