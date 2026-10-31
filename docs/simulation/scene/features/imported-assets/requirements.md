# Imported assets requirements

## Outcome

A generated scene is dressed with assets a reviewer recognises at the right
scale, each traceable to a reviewed licence and to the exact bytes the simulator
loads, and each cheap enough that a thousand-scene corpus stays buildable.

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
for ordinary and distant ones. The initial set is 13-30 mesh families, 16-24
material families, and 3 sky lighting assets, within 1 GiB compressed.

Each catalogue entry declares its collision as `runtime_mesh`, `proxy`, or
`none`. A reachable or protected scene object collides through its decimated
runtime mesh; `KINEMATIC_VISUAL` requires `none`. A separate proxy, used only
when measured cost or unreliable contact requires it, is at most:

| Scene object | Proxy |
| --- | --- |
| Ordinary clutter | one primitive, or one convex hull of at most 32 vertices; four primitives only when one cannot bound the clearance |
| Car or van | eight primitives, or four convex hulls of at most 32 vertices |
| Bicycle, shovel, hose reel, bin, or furniture | two boxes, capsules, or cylinders; four with recorded clearance |
| Tree | a trunk cylinder or capsule plus two canopy volumes where the mast can reach |

| Requirement | Anchored in |
| --- | --- |
| Every imported family is acquired from a reviewed CC0 source, and the entry records its author, page, revision, licence, and source hash. A stylized low-poly pack is not accepted anywhere. | `ENV-010` |
| The simulator loads the prepared runtime GLB and never a source mesh. The prepared GLB, its derived OpenUSD layer, and its textures agree on bounds, transforms, topology counts, UVs, and material slots. | `ENV-010` |
| The prepared files live in the project asset store under content-addressed keys and are fetched by a Git-tracked lock manifest; no ordinary run and no test fetches them implicitly. | `ENV-009` |
| A family declares one of a small set of origins and one of a small set of consumer profiles. Only the accepted review profile may select an imported family; a development fixture is mechanically unselectable by an accepted consumer. | `ENV-006` |
| Runtime composition is one generic catalog loop. Adding a family must not add per-family geometry code, bounds code, or backend code. | `ENV-009` |
| A loose asset that can be pushed is `DYNAMIC_RIGID`, and furniture or a mounted scene object is `STATIC_COLLIDABLE`. A scene object proven outside the task region may be visual-only. | `ENV-013` |
| A `DYNAMIC_RIGID` asset starts above its support by the greater of `0.005 m` or one percent of its prepared height. A static collider keeps zero clearance, and neutral placement is unchanged. | `ENV-013` |
| The reviewed material catalogue covers concrete, tarmac, paving, stone, compact and loose gravel, dirt, mud risk, grass, soil, decking, brick, smooth render, roughcast, clean and weathered painted masonry, slate, timber, and metal. | `ENV-005` |
| Each texture channel is verified against its recorded pin before it enters a render profile. Diffuse is sRGB; roughness, normal, and displacement are linear. | `ENV-009` |
| Review derivatives are at most 1024 px, fast derivatives at most 512 px, and ordinary development derivatives at most 128 px. The smallest pack is content-addressed so an ephemeral worktree fetches instead of re-acquiring 1K sources. | `ENV-009` |
| Tiling scale is computed per box face from the texture's recorded real-world size, and a seeded quarter-turn or offset may change appearance but never geometry, the job specification, physical material, collision, or cleanability. | `ENV-006` |
| Glass and uPVC use dedicated material parameters rather than an image texture. A privacy-glazing tag changes appearance only; the pane stays `GLASS` and keeps its cleanability. | `ENV-006` |
| Reprocessing one source produces the same prepared hash and the same manifest, so a reviewed asset cannot change silently. | `ENV-008` |
| A scene's asset closure names every file the OpenUSD stage reaches, with its exact hash and a resolver-context digest, and a scene is validated only against a matching closure. | `ENV-008` |
| --- | --- |

## Acceptance

### The exact prepared asset is the one that loads

- Given any selectable family,
- when its integrated OpenUSD stage and render are produced,
- then the OpenUSD stage reference, the catalog entry, and the prepared GLB hash
  agree, and the simulator loads that GLB rather than a placeholder box.

### A stylized or unlicensed asset is refused

- Given a catalog record that is missing, altered, unlicensed, or from a
  stylized pack,
- when the catalog is prepared or resolved by an accepted consumer,
- then the run refuses with a stable reason before any backend call.

### Occupied clutter changes a clearance

- Given the fixed dense-clutter job site,
- when the vehicle, bicycle, patio chair, and hose reel are compiled,
- then at least one route or base clearance changes while nominal access stays
  available.

### A changed upstream channel is refused

- Given a texture channel whose recorded pin differs from the downloaded file,
- when preparation validates the source,
- then it refuses before producing a prepared catalog.

## Out of scope

- Branded vehicles and consumer products.
- High-detail interiors, deformable hoses, and articulated bicycle physics.
- Photorealistic appearance and calibrated sim-to-real transfer.
- Publishing an acceptance pack to a public namespace.
- A learned asset generator.
