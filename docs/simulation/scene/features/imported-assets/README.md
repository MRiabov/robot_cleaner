# Imported assets

The curated CC0 meshes and material textures a scene is dressed with: cars,
bicycles, tools, tyres, garden furniture, toys, hose reels, storage, and the
architectural and ground textures behind every wall and road.

## What this is

Imported assets are opaque leaves. The generator places them by catalog entry,
bounds, and interaction role, and never by asset-specific code. Each family is
acquired from a reviewed CC0 source, prepared offline into a decimated runtime
GLB, a derived OpenUSD layer, and an optional bounded collision proxy, and
fetched from the project asset store by a lock manifest. The simulator loads the
prepared runtime GLB, never a source mesh.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Vegetation](../vegetation/README.md): the foliage catalog and its collision
  authority.
- [The asset store](../../../../infrastructure/assets.md): where the prepared
  files live and how they are fetched.

## Consumes

| Data model | Producer |
| --- | --- |
| `SurfaceMaterial`, `InteractionRole` | `src/robot_cleaner/scene/model/` |
| `AssetClosure`, `AssetClosureEntry` | `src/robot_cleaner/simulation/evaluation/artifact_contracts.py` |
| `RuntimeRenderProfile` | `src/robot_cleaner/evaluation/evidence/visual_rendering.py` |

## Owns

- the curated mesh and material catalogue, its families, and its selection;
- offline acquisition, decimation, texture preparation, and the derived OpenUSD
  layer for each family;
- the collision declaration of every family;
- the catalog profile split that keeps development fixtures out of accepted
  scenes;
- the lock manifest and the asset closure a scene is validated against.
