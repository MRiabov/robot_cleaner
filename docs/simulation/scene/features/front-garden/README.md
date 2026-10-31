# Front garden

The strip between the house and the street: lawn, beds and edging, paths and
drives, walls, fences and hedges, pedestrian and vehicle opening panels, steps,
stairs, landings, railings, retaining edges, lightwells, pots, and fixed
fixtures.

## What this is

The front garden owns approach and access: how a technician reaches the
entrance, where a vehicle can stand, where the job site edge runs, and which
raised or lowered ground has to be crossed to get to a door. It also owns the
reviewed frontage families, so a raised Dublin terrace does not re-roll a
suburban driveway and a wide Tralee frontage does not lose its rendered wall and
piers. `behaviour.md` does not apply: an opening panel is scene content whose
hinge and angle are kept as data, and the runtime never sends it an actuator
command.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Street base](../street-base/README.md): the public ground this garden meets.
- [Backyard](../backyard/README.md): the side passage this garden opens onto.

## Consumes

| Data model | Producer |
| --- | --- |
| `ResidentialSiteTopology` | [house structure](../house-structure/data-models.md) |
| `DoorThresholdAnchor`, `GateAnchor`, `StepAnchor`, `PathAnchor` | `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` |
| `HeightFieldTerrain` | [terrain](../terrain/data-models.md) |

## Owns

- the frontage family, its job site edge heights, and its opening-panel
  patterns;
- the front lawn, beds, paths, drives, steps, landings, railings, retaining
  edges, and lightwells;
- the pedestrian, driveway, and side-passage opening panels and their motion;
- the garden region tree and its deliberate access connections.
