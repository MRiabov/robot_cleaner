# Vegetation

Trees, hedges, shrubs, topiary, plants, and planters, as low-resolution forms
that stay recognisable after decimation: trunk, root, branch, canopy, hedge,
shrub, topiary, and plant.

## What this is

Vegetation owns the planting a technician has to work around. A tree is an
assembly with separately selectable roots, trunk, branches, and canopy, so a
root envelope can change a route or a support decision without the canopy
silently taking the blame. Reachable planting is one conservative collidable
box; foliage that is proven outside the task interaction region is drawn and
nothing more.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Front garden](../front-garden/README.md) and
  [backyard](../backyard/README.md): the regions vegetation is grounded on.
- [Imported assets](../imported-assets/README.md): the imported foliage this
  feature composes.

## Consumes

| Data model | Producer |
| --- | --- |
| `ResidentialRegionTree`, `ResidentialGardenComposition` | [front garden](../front-garden/data-models.md) |
| `HeightFieldTerrain` | [terrain](../terrain/data-models.md) |
| prepared foliage GLB and its catalog entry | [imported assets](../imported-assets/data-models.md) |

## Owns

- the vegetation forms and their procedural meshes;
- tree assembly identity, support placement, and the root, trunk, branch, and
  canopy split;
- which planting is reachable, protected, and collidable;
- hedge runs along a job site edge, hedge caps on low walls, and the clearance
  they must leave.
