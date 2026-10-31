# Vegetation data models

## Models

### `VegetationGeometry`

One bounded vegetation member with a recognisable mesh.

| Field | Unit | Meaning |
| --- | --- | --- |
| centre `x/y/z`, size `x/y/z` | metres | conservative bounds, as for a box |
| `roll_deg`, `pitch_deg`, `yaw_deg` | degrees | orientation |
| `form` | — | `TRUNK`, `ROOT`, `BRANCH`, `CANOPY`, `HEDGE`, `SHRUB`, `TOPIARY`, `PLANT` |
| `variation_seed` | — | seed for the member's mesh variation |

The mesh is built from the bounds, the form, and the seed, so two members with
one seed and one bound are identical. Bounds remain the conservative truth even
where the mesh is smaller.

### Tree assembly identity

A tree is an aggregate: one semantic root named by `tree_assembly_id`, and
members named by suffix. `tree_assembly_lifts` carries the declared root and
branch envelopes that raised the assembly, so a route change can name the
reason.

Invariants: every member of one tree shares the assembly root; the assembly is
grounded on its owning region; a root or branch envelope that is declared must
exist as geometry.

### Imported foliage instance

An imported bush, hedge, or vine instance names its prepared GLB, its catalog
entry, its owning semantic shrub or hedge, and its visual-only role.

Invariants: the owning semantic instance still exports one collidable box; the
instance itself carries no collision; the prepared file hash matches the
catalog.

### Planting placement

A planting element is a garden placement: `semantic_id`, `region_id`,
`category = VEGETATION`, `placement_kind`, `support_material`,
`connection_type`, and whether it deliberately blocks access.

Invariants: the region exists, the support material matches the owning region,
and an element that blocks access says so.

## Enums

`VegetationForm` — `TRUNK`, `ROOT`, `BRANCH`, `CANOPY`, `HEDGE`, `SHRUB`,
`TOPIARY`, `PLANT`.

`GardenContentCategory` — `STRUCTURE`, `VEGETATION`, `UTILITY`, `CLUTTER`,
`EXCLUSION`.

`GardenConnectionType` — `WALKABLE`, `GATED`, `BLOCKED`.

Imported foliage families — `BUSH`, `HEDGE`, `VINE`.

`SceneObjectKind` values owned here: `TREE_TRUNK`, `TREE_ROOT`, `TREE_BRANCH`,
`TREE_CANOPY`, `HEDGE`, `SHRUB`, `PLANT`, `PLANTER`, `CANOPY`.

## Invariants

- One semantic id per planting member, and the member's parent is its assembly
  or its planter.
- A visual-only vegetation instance is never the only description of a reachable
  obstacle.
- A hedge cap inherits the wall's top datum rather than the terrain datum.
- A protected planting element keeps its protected flag through every later
  consumer.
