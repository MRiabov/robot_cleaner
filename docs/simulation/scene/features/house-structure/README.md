# House structure

The shell the job is sold on: walls with real apertures, floors and levels, a
roof that closes, gables, gutters and downpipes, chimneys, rear and side
extensions, and the neighbouring shells a camera sees behind it.

## What this is

House structure owns everything that holds a building up and closes its volume,
and it owns nothing that fills an aperture: a wall is compiled with the hole
already in it, and the [openings](../openings/README.md) feature fills the hole.
It owns the settlement form, so a terrace, a semi-detached house, a detached
house, and a bungalow physically share walls, width, storeys, and roof rather
than carrying a different label on one shell. `behaviour.md` does not apply,
because a house does not move, and `architecture.md` is not present because the
requirements and data models describe the assembly.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Openings](../openings/README.md) and [glazing](../glazing/README.md): what
  fills the apertures this feature leaves.
- [Terrain](../terrain/README.md): the ground the foundation is bound to.

## Consumes

| Data model | Producer |
| --- | --- |
| `HeightFieldTerrain`, `ResidentialTerrainProfile` | [terrain](../terrain/data-models.md) |
| `ResidentialPaneSurface` | [openings](../openings/data-models.md) |
| `ResidentialAnchor`, `AnchorConnection` | `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` |

## Owns

- the settlement form and the house topology: width, depth, setback, storeys,
  roof form, and party walls;
- the wall assembly and its apertures, with a real hole and no solid wall behind
  it;
- roofs, gables, fascia and soffit, chimneys and pots, gutters and downpipes;
- extensions and the adjoining house shells, including their apertures;
- the house aggregate: one single-parent ownership tree rooted at the house.
