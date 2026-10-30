# Backyard requirements

## Outcome

A generated job site either gives the robot a rear route it can actually drive
and a rear garden whose contents a reviewer can inspect, or it says in a stable
way why it cannot, and the job is adjusted rather than faked.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| A property owns zero, one, or two structural rear accesses, never more than one per house side. Every access has stable passage, route, and optional opening-panel ids. | `ENV-003`, `ENV-005` |
| Rear access is compiled from the actual rear-door anchor, not from a fixed garden coordinate. A landing bridges the threshold to the seeded deck or patio, and the deck is centred on that landing. | `ENV-013` |
| Rear patios, decks, mixed ground, split levels, extensions, conservatories, sheds, greenhouses, pergolas, raised beds, retaining structures, clotheslines, storage, compost, utility cabinets, taps, hose-source anchors, and water exclusions are generated where the profile calls for them. | `ENV-005` |
| Every rear scene object has an owning or supporting region or an attachment, and floating or unsupported geometry is refused. | `ENV-013` |
| A narrow or obstructed route records `REVERSE_ONLY`, `NO_TURNAROUND`, or a stable blocked reason. It is never advertised as nominal executable access. | `ENV-003` |
| A rear route includes a retreat or an explicit no-turnaround recovery contract. | `ENV-003` |
| When no structural access exists, or no recorded access route is executable, rear windows stay as physical scene objects but leave the assigned job. | `ENV-004` |
| A party-wall strip is recorded as blocked access and is never built as a false door. | `ENV-003` |
| A water feature, pond, or other protected water region is physical geometry and a recorded refused region; the robot may not enter it. | `ENV-003` |
| A tap or hose-source anchor is part of the job specification, and it never implies a connected or flowing hose. | `ENV-001` |
| Every property owner's garden closes at the rear lot edge with grounded, seeded-height timber panels and posts that stay clear of rear structures. | `ENV-005` |
| Side utilities that protrude into the passage are mounted on the house and have a seeded, real clearance, so the recorded passage width matches what is there. | `ENV-006` |
| Opening panels that guard a rear access record their hinge, angle, moving assembly, and motion envelope in the same contract the front panels use. | `ENV-010` |

## Acceptance

### A nominal rear access is executable

- Given a supported rear territory with a rear door,
- when the scene is compiled,
- then the landing meets the threshold, the deck or patio is centred on the
  landing, a route reaches the deck, and a retreat or a safe job completion
  stays inside the region.

### A narrow passage is not reported as nominal

- Given a seeded side passage with insufficient turn or traversal clearance,
- when the access truth is compiled,
- then the route records `REVERSE_ONLY`, `NO_TURNAROUND`, or a blocked reason,
  and no nominal route claims it.

### A party wall is not a door

- Given a house whose side is attached to a neighbour,
- when the rear access is compiled,
- then the blocked strip is recorded as blocked access, no opening panel is
  built there, and no rear route starts through it.

### Rear work leaves the job when the route cannot exist

- Given a topology with no structural rear access,
- when the job specification is generated,
- then the rear windows keep their scene identity and their pane surfaces, and
  they are not required targets.

### A water feature is refused to the robot

- Given a garden with a pond or a water feature,
- when the scene is compiled,
- then the feature is physical geometry and its footprint is a refused region.

## Out of scope

- Water chemistry, pumps, and pond life.
- Hose dynamics, hose length simulation, and a connected-hose description.
- Outbuilding interiors, and using an outbuilding as a workspace.
- Rear-lane or shared-alley right of way beyond the recorded access topology.
