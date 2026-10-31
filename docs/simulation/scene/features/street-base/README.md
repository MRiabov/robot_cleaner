# Street base

The public ground along the job site edge and the crossing into the property
owner's lot: road, footpath, grass verge, kerb, driveway crossing, drains, and
the foundation slab the house sits on.

## What this is

Street base owns the transition from public ground to private ground. It decides
where the road datum is, how the kerb and verge sit against it, whether a
driveway crosses the footpath, and where the foundation meets the terrain. It
never owns a ground body of its own: every element here is a region of the
terrain height map or an explicit member joined to it.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Terrain](../terrain/README.md): the map these regions sit on.
- [Front garden](../front-garden/README.md): what the crossing leads to.

## Consumes

| Data model | Producer |
| --- | --- |
| `HeightFieldTerrain` | [terrain](../terrain/data-models.md) |
| `ResidentialSiteTopology` | [house structure](../house-structure/data-models.md) |
| `ResidentialAnchor`, `AnchorConnection` | `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` |

## Owns

- the road, footpath, verge, kerb, drain, and crossing members;
- the foundation slab and its join to the terrain;
- the public-versus-private ownership split along the frontage;
- the continued street inside the neighbourhood context.
