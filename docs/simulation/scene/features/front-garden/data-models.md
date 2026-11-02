# Front garden data models

## Models

### `ResidentialRegionTree` and `ResidentialRegion`

The rooted containment tree of the garden and the job site.

| Field | Unit | Meaning |
| --- | --- | --- |
| `root_region_id` | — | the region that contains the rest |
| `regions` | at most `128` entries | every region in the tree |
| `region_id`, `parent_region_id` | — | containment |
| `polygon` | metres | the region footprint in the job site frame |
| `vertical_extent_band` | metres | inclusive `minimum_z_m` and `maximum_z_m` |
| `material` | — | `SurfaceMaterial` |
| `use` | — | `FRONT`, `SIDE`, `REAR`, `LAWN`, `BED`, `DRIVE`, `PATH`, `PATIO`, `DECK`, `GRAVEL`, `RETAINING`, `WATER_EXCLUSION`, `STRUCTURE` |
| `traversable` | — | whether the robot may cross it |
| `contents`, `anchor_ids` | — | the members and joins the region owns |
| `connections` | — | deliberate access or blockage entries |
| `capability_manifest` | — | which pairs of uses may not overlap |

Invariants: one root; every region has one parent except the root; a child stays
inside its parent polygon; a forbidden overlap is refused; a required connection
names two regions and two anchors; the order of the regions never changes the
result.

### `GardenPlacement`

One placed element and the region that supports it.

| Field | Unit | Meaning |
| --- | --- | --- |
| `semantic_id` | — | the placed element |
| `region_id` | — | its owning region |
| `category` | — | `STRUCTURE`, `VEGETATION`, `UTILITY`, `CLUTTER`, `EXCLUSION` |
| `placement_kind` | — | the content family name |
| `support_material` | — | the material it rests on |
| `connection_type` | — | `WALKABLE`, `GATED`, `BLOCKED` |
| `deliberately_blocks_access` | — | required when the connection is blocked |

Invariants: the region exists, the support material equals the region's
material, and a blocked connection is declared deliberate.

### `ResidentialGardenComposition`

The compiled region tree plus its placements, with a lookup from region id to
region. It refuses unowned, unsupported, or silently blocking contents.

### `FrontagePalette`

The compatible axes for one frontage family: `boundary_family`, `pier_family`,
`leaf_patterns`, `boundary_material`, `boundary_height_range_m`,
`gate_height_range_m`, `gate_material`, `gate_post_width_m`, and
`iron_railing_plinth`.

Invariants: the seeded heights stay inside their declared ranges; the pattern is
one of the family's patterns; the material matches the family.

### `OperableGateState`

One hinged opening panel and its motion truth.

| Field | Unit | Meaning |
| --- | --- | --- |
| `gate_id` | — | the panel |
| `hinge_edge` | — | `WEST` or `EAST` |
| `hinge_x_m`, `hinge_y_m` | metres | hinge position in the job site frame |
| `opening_angle_deg` | degrees | current angle, `0` to `110` |
| `maximum_opening_angle_deg` | degrees | declared limit, at most `110` |
| `motion_envelope` | — | `OrientedBox` swept by the moving assembly |
| `moving_member_ids` | — | the panel, its boards or bars, its handle, and its hinge straps |

Invariants: the current angle never exceeds the limit; the panel id is in its
own moving assembly; the moving ids are unique.

## Enums

`RegionUse` — `FRONT`, `SIDE`, `REAR`, `LAWN`, `BED`, `DRIVE`, `PATH`, `PATIO`,
`DECK`, `GRAVEL`, `RETAINING`, `WATER_EXCLUSION`, `STRUCTURE`.

`RegionTreeReason` — `DUPLICATE_REGION`, `MISSING_ROOT`, `MISSING_PARENT`,
`CYCLE`, `MULTIPLE_OWNERS`, `INVALID_POLYGON`, `OUTSIDE_PARENT`,
`FORBIDDEN_OVERLAP`, `DISCONNECTED_REQUIRED_ANCHOR`,
`INVALID_CONNECTION_REFERENCE`, `UNSTABLE_ORDERING`.

`FrontageStyle` — `dublin-iron-terrace`, `dublin-high-wall`,
`tralee-rendered-drive`, `tralee-timber-garden`, `irish-low-wall`.

`GateLeafPattern` — `plain-vertical`, `diamond-braced`, `graduated-vertical`,
`timber-boarded`.

`GateHingeEdge` — `WEST`, `EAST`.

## Invariants

- A region polygon is simple and its vertical extent band is ordered.
- Region order never changes the compiled result.
- One panel has one hinge and one moving assembly.
- The region tree is the only owner of a garden footprint.
