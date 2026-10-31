# Backyard

The area behind the house and the way into it: side and rear access, rear lawns
and split levels, patios and decks, sheds, greenhouses, pergolas, raised beds,
retaining structures, clotheslines, storage and compost, utility cabinets and
taps, water exclusions, and the rear lot edge.

## What this is

The backyard owns the rear half of the job. It decides whether the robot can get
behind the house at all, what it has to drive over and around once it is there,
which rear windows belong to the job, and where a water feature or a utility tap
sits. When no structural rear route is executable, the rear windows stay in the
scene but leave the assigned job, because a robot is not asked to reach a
backyard its job site makes impossible to enter.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Front garden](../front-garden/README.md): the side passage this area is
  reached through.
- [Vegetation](../vegetation/README.md): the planting it shares the rear with.

## Consumes

| Data model | Producer |
| --- | --- |
| `ResidentialAccessRoute`, `AccessRouteMode` | [front garden](../front-garden/README.md) |
| `ResidentialRegionTree` | [front garden](../front-garden/data-models.md) |
| `HeightFieldTerrain` | [terrain](../terrain/data-models.md) |
| `DoorThresholdAnchor` | `src/robot_cleaner/simulation/scene/infrastructure/anchors.py` |
| `WindowApproachPose` | [navigation](../../../../policy/features/navigation/data-models.md) |
| the mobility-hold pose | [control loop](../../../../runtime/features/control-loop/data-models.md) |

## Owns

- zero, one, or two structural rear accesses, their passages, and their routes;
- rear patios, decks, outbuildings, raised beds, clotheslines, storage, compost,
  utilities, and water exclusions;
- the rear lot edge;
- whether a rear window is in the job at all.
