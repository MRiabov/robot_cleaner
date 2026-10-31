# Interior dressing

The rooms a cleaning-head camera sees through transparent glass: floors,
ceilings, storey separation, opposite and partition walls, curtains, lamps, and
basic furniture and plants.

## What this is

A cleaning head works centimetres from a pane, so an empty house volume is not a
neutral backdrop: it shows sky, the far side of the building, or nothing, and it
makes both review images and camera data implausible. Interior dressing puts a
bounded, seeded room behind every review-visible pane. It is visual-only
geometry. It never changes pane truth, routes, collision, or what the job
counts.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Glazing](../glazing/README.md): the glass this is seen through.
- [House structure](../house-structure/README.md): the levels and walls it sits
  inside.

## Consumes

| Data model | Producer |
| --- | --- |
| house shell profile, levels, and apertures | [house structure](../house-structure/README.md) |
| `ResidentialPaneSurface` | [openings](../openings/data-models.md) |
| `SurfaceMaterial` | `src/robot_cleaner/simulation/scene/infrastructure/materials.py` |

## Owns

- the room shell behind each storey, including floors, ceilings, and closures;
- curtains, lamps, and the bounded furniture set;
- the sightline-closure rule and its refusals;
- the visual-only interaction role of every interior member.
