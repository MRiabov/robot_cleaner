# House structure data models

## Models

### `ResidentialSiteTopology`

One sampled job site in the job site frame.

| Field | Unit | Meaning |
| --- | --- | --- |
| `settlement_family` | — | `TERRACE`, `SEMI_DETACHED`, `DETACHED`, `BUNGALOW` |
| `house_form` | — | the profile-selected form, such as `two-storey-semi` |
| `lot_width_m`, `lot_depth_m` | metres | the property owner's lot; the depth carries a sampled rear-garden depth (`7`, `9`, `13`, or `30` m) behind the fixed rear frontage line |
| `lot_origin` | metres | south-west corner in the job site frame |
| `house_translation` | metres | house offset inside the lot |
| `front_setback_m` | metres | distance from the lot edge to the front elevation |
| `corner_condition` | — | whether the lot returns on a corner |
| `road_width_m`, `footpath_width_m`, `verge_width_m`, `kerb_width_m` | metres | street widths |
| `neighbour_west_offset_m`, `neighbour_east_offset_m` | metres | neighbour spacing |
| `boundary_variant`, `drive_variant`, `gate_variant` | — | reviewed frontage families |

Invariants: the derived `active_lot`, `stay_region`, and `no_go_regions` are
computed from these fields, so the lot, the work region, and the refused regions
cannot disagree.

### Geometry forms

| Data model | Fields | Used for |
| --- | --- | --- |
| `BoxGeometry` | centre `x/y/z` in metres, size `x/y/z` in metres, `roll_deg`, `pitch_deg`, `yaw_deg` | walls, lintels, sills, gutters, downpipes, chimney stacks, flat roofs |
| `GablePrismGeometry` | centre, size, `pitch_deg` | a closed vertical triangular gable end, a mesh and not a horizontal extrusion |
| `HipRoofGeometry` | box fields | a hipped roof with a finite ridge along the long axis |

Invariants: scene bounds derive centrally from the geometry and its transform; a
consumer never caches its own bounds.

### `HouseAggregateInput` and `CompiledAggregateScene`

`HouseAggregateInput` holds the aggregate id, the root member id, and the
members. Each `HouseStructuralMember` names its geometry, its child ids, and its
interaction role. `CompiledAggregateScene` is the compiled result: the ordered
scene objects, where they came from, and the joins the compiler proved.

Invariants: one root per house, single-parent ownership, no cycles, and a member
that no root reaches is refused.

### `ResidentialGenerationProfile`

The constraints handed to the grammar: `profile_id`, `building_forms`,
`required_features`, `optional_features`, `min_optional_features`,
`max_optional_features`, `difficulty`, and `source_reference`. A profile
describes a family of valid job sites, not one finished job site.

## Enums

`SettlementFamily` — `TERRACE`, `SEMI_DETACHED`, `DETACHED`, `BUNGALOW`.

`SceneObjectKind` values owned here: `HOUSE`, `ELEVATION_WALL`, `ROOF`,
`ROOF_RIDGE`, `ROOF_FASCIA`, `ROOF_SOFFIT`, `GABLE`, `CHIMNEY`, `GUTTER`,
`DOWNPIPE`, `EXTENSION`, `NEIGHBOUR_HOUSE`.

`AggregateCompilationReason` — the stable refusals: a duplicate id, a missing
root, a missing parent, a cycle, several owners, an over-large assembly, and an
unreachable member.

## Invariants

- A wall declares its apertures, and the aperture volume is empty geometry.
- Every house member is owned once and reached from the root.
- A roof covers the walls it belongs to and never intersects its own chimney
  stack.
- Storey levels are ordered and shared with the openings that reference them.
