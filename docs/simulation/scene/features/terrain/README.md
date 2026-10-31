# Terrain

The one height map a scene rests on. Road, footpath, verge, kerb, the property
owner's lot, drives, paths, lawns, beds, and garden ground are regions of that
map, not separate ground bodies.

## What this is

Terrain owns the vertical datum of the whole setting: how far the house pad sits
above or below the road, how the change is carried across the frontage, and
which material each region has. It owns the support queries the robot's wheels
and outriggers read, so that ground support is answered by geometry rather than
by a material label. `architecture.md` and `behaviour.md` do not apply: the
requirements and data models describe the whole machinery, and terrain does not
move or publish a separate contract.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Street base](../street-base/README.md): the road and footpath regions laid on
  this map.

## Consumes

| Data model | Producer |
| --- | --- |
| `EnvironmentDifficulty` | `src/robot_cleaner/simulation/scene/infrastructure/construction/generation_profile.py` |
| `Point2D`, `Polygon2D` | [shared geometry primitives](../../../../shared/geometry/primitives/README.md) |
| `SurfaceMaterial` | `src/robot_cleaner/simulation/scene/infrastructure/materials.py` |

## Owns

- the scene's only terrain height map and its digest;
- the frontage profile, the requested and realised grade, and the transition
  type;
- the material regions of the ground;
- the support, slope, and roughness answers used by spawn and stability checks.
