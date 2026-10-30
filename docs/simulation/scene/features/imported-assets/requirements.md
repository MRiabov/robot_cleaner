# Imported assets requirements

## Outcome

## Requirements

The preparation budgets set by
[imported-assets ADR 01](ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).
They are ceilings, not targets; an exception needs a failed visual review at
the ceiling plus measured render and collision cost.

| Family | Rendered and collidable mesh, triangles | Distant visual-only mesh, triangles |
| --- | ---: | ---: |
| Car or van | 12,000 | 3,000 |
| Bicycle | 5,000 | 1,000 |
| Bin, bench, table, large planter, or large tool | 3,000 | 800 |
| Shovel, tyre, toy, pot, or small clutter | 1,000 | 300 |
| Tree or large vegetation cluster | 8,000 | 2,000, or a billboard |

Ordinary imported objects default to 900 triangles, with a 300-triangle tier
for tiny or simple ones. Fewer than a fifth of the selected families may use up
to 1,500 when a complex mesh fails recognition at 900. The count is taken from
the prepared GLB.

Textures are at most 1024 px per side for foreground review assets and 512 px
for ordinary and distant ones. The initial set is 13-30 model families, 16-24
material families, and 3 sky lighting assets, within 1 GiB compressed.

Each catalogue entry declares its collision as `runtime_mesh`, `proxy`, or
`none`. A reachable or protected object collides through its decimated runtime
mesh; `KINEMATIC_VISUAL` requires `none`. A separate proxy, used only when
measured cost or unreliable contact requires it, is at most:

| Object | Proxy |
| --- | --- |
| Ordinary clutter | one primitive, or one convex hull of at most 32 vertices; four primitives only when one cannot bound the clearance |
| Car or van | eight primitives, or four convex hulls of at most 32 vertices |
| Bicycle, shovel, hose reel, bin, or furniture | two boxes, capsules, or cylinders; four with recorded clearance |
| Tree | a trunk cylinder or capsule plus two canopy volumes where the mast can reach |

## Acceptance

## Out of scope
