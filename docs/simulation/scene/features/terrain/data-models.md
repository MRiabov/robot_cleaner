# Terrain data models

## Models

### `HeightFieldTerrain`

The sampled ground of one scene, in the job site frame.

| Field | Unit | Meaning |
| --- | --- | --- |
| `semantic_id` | — | stable id of the map; `terrain.site.heightfield` in the generated scene |
| `origin_x_m`, `origin_y_m` | metres | site-frame position of sample `[0][0]` |
| `horizontal_scale_m` | metres | spacing between samples; `0.5` in the generated scene |
| `vertical_scale_m` | metres | multiplier that turns an integer sample into metres; `0.002` |
| `height_samples` | signed integer samples | rectangular grid, at least `2` by `2`, equal row width |

Invariants: one map per scene; the digest of this data model is the manifest's
terrain identity; `height_at_m` interpolates the four surrounding samples, the
same piecewise-linear ground a backend builds from them, and holds the nearest
edge sample outside the grid rather than extrapolating; no second ground body
may exist. The grid is rectangular: it carries the street and opposite row in
front and reaches past the deepest sampled rear lot, so a long garden is still
ground and generation refuses a lot outside the map.

### The terrain-region declaration on a scene object

A `SceneObject` carries `terrain_region: bool`, false by default. True means the
scene object is a region of the one height map: the exporter aliases it to the
terrain prim, the physics builder treats it as part of the one `hfield`, and the
loader binds it to the one terrain entity. A scene object with a ground material
that is neither a declared region nor an explicit structure is refused, so a new
ground family cannot silently become a second body.

Invariants: the declaration is the only authority for terrain membership; the
three id constants in the exporter modules are deleted; a consumer that needs
the set derives it from the scene.

### `FrontageGroundProfile`

The one road-to-pad ground a graded scene carries, in the job site frame.

| Field | Unit | Meaning |
| --- | --- | --- |
| `lot_minimum_x_m`, `lot_maximum_x_m` | metres | the graded span, covering the lot and its bearing slabs |
| `road_upper_edge_y_m` | metres | the far edge of the road; beyond it the public ground is the job-site datum |
| `apron_end_y_m` | metres | where the level apron ends and the climb to the pad begins |
| `house_pad_y_m` | metres | the lattice line on or before the house front, where the pad begins |
| `pad_apron_y_m` | metres | where the level platform reaches forward to the window approach strip |
| `road_surface_height_m` | metres | the level apron height |
| `house_pad_height_m` | metres | the flat pad height under the house |
| `entrance_corridor_x_min_m`, `entrance_corridor_x_max_m` | metres | the stair corridor cut through the platform, or absent on a continuous grade |

Invariants: the profile is the ground the height map samples and the ground
the frontage placement reads, so a house, its hardscape, and its garden cannot
land on different datums; a structural transition places explicit stairs and
terraces between the apron and the pad and the height map never turns them into
a driveable ramp; the platform reaches forward far enough to hold a window
approach, except inside the entrance corridor where the stairs stay; soft
relief belongs to the active lot, so the street and the neighbours keep the
job-site datum; every ground-borne component is mounted on the sampled height
map, not on the base grade beneath it; a long fence or hedge follows the
sampled ground along its long axis instead of spanning it level.

### `ResidentialTerrainProfile`

The semantic request and the recorded frontage relationship.

| Field | Unit | Meaning |
| --- | --- | --- |
| `semantic_id`, `profile_id` | — | stable ids |
| `terrain_case` | — | ground family, such as `uneven-grass` or `longitudinal-slope` |
| `difficulty` | `0` to `3` | relief amplitude setting |
| `generation_seed` | — | seed that produced the relief |
| `support_intent` | — | `continuous-rigid-ground` |
| `frontage_grade_case` | — | the requested grade, written as `<value>-degree` |
| `frontage_grade_deg` | degrees | requested grade, `-30` to `+30` |
| `frontage_transition` | — | `level`, `continuous-slope`, `slope-steps-landing`, `terraces-retaining-stairs` |
| `frontage_target_rise_m` | metres | realised rise after the cap |
| `frontage_elevation_cap_m` | metres | `1.5` |
| `frontage_road_datum_y_m`, `frontage_house_pad_datum_y_m` | metres | the two datums |
| `frontage_road_surface_height_m`, `frontage_road_base_height_m` | metres | recorded road heights |
| `frontage_road_lower_edge_y_m`, `frontage_road_upper_edge_y_m` | metres | the road run |
| `frontage_access_start_y_m` | metres | where the transition begins |
| `frontage_grid_resolution_m` | metres | `0.25` |
| `frontage_grid_adjustment_m` | metres | placement snapped onto the terrain grid |

Invariants: the request is a request, so the backend keeps the height map it
actually built; the grid adjustment never exceeds half a cell; the requested
grade and the realised macro grade are separate fields and neither is derived
from the other.

### `VerticalExtentBand`

An inclusive vertical extent band in metres (`minimum_z_m`, `maximum_z_m`) used
by terrain and region placement. A reversed vertical extent band is refused.

### `SurfaceEntry` and `SurfaceEvidence`

A geometry-only support candidate: a `geometry_id` and the compiled geometry.
It deliberately carries no semantic type, so support is answered from geometry
rather than from what the scene object is called. The answer is a
`SurfaceEvidence` that carries the coordinate, the height, the normal, the
grade, the clearance, the tolerance, the selected geometry id, and the reason.

## Enums

`SurfaceMaterial` — the ground and material vocabulary:
`CONCRETE`, `TARMAC`, `PAVING`, `STONE`, `GRAVEL_COMPACT`, `GRAVEL_LOOSE`,
`DIRT`, `MUD_RISK`, `GRASS`, `SOIL`, `DECKING`, `BRICK`, `RENDER`, `ROUGHCAST`,
`PAINTED_MASONRY`, `WEATHERED_PAINTED_MASONRY`, `SLATE`, `GLASS`, `TIMBER`,
`METAL`, `UPVC`, `INTERIOR_PAINT`, `TEXTILE`, `CERAMIC`, `WARM_LIGHT`.

`SurfaceReason` — the support answer: `SUPPORTED`, `UNSUPPORTED`, `FLOATING`,
`EMBEDDED`, `OUTSIDE_TERRAIN`.

## Invariants

- The height sample grid is rectangular and never resampled by a consumer.
- Only one part of the scene description owns the ground; every other member
  is placed on top of
  it and states the support it expects.
- A support answer names the geometry it read, so a refusal can point at the
  scene object that failed.
- The map is regenerated from the seed and the generator revision, never edited
  in place.
