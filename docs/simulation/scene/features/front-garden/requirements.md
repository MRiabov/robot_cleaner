# Front garden requirements

## Outcome

A technician reaches the entrance over ground and through an opening that a
reviewer recognises as that frontage family, and the compiled access geometry
either supports the robot or says why it does not.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| The front garden carries lawns, planted beds with edging, stone, concrete, paving, gravel, and dirt paths and drives, walls, fences, and hedges, pedestrian and vehicle opening panels, entrance steps, stairs, landings, ramps and railings, retaining edges, lightwells, pots, planters, and fixed fixtures. | `ENV-005` |
| A region tree owns the garden: every region names its parent, its polygon, its vertical extent band, its material, its use, and whether it is traversable. A region outside its parent, or a forbidden overlap, is refused. | `ENV-006` |
| An access connection is either geometric or a deliberate connection decision; a blocked connection must say it is deliberate. Silent blockage is refused. | `ENV-003` |
| The frontage family fixes compatible axes before objects are placed: edge family, opening arrangement, opening-panel pattern, and pier family. A raised Dublin terrace keeps no in-lot driveway and low plinths with iron railings; a wide Tralee frontage keeps a driveway between rendered walls and piers. | `ENV-005`, `ENV-006` |
| Seeded variation within a family changes job site edge and opening-panel height, railing spacing, and the count and bracing of the bars; it never changes the family's topology. | `ENV-006` |
| Job site edge heights stay inside their family range: `0.85` to `1.20 m` for a low wall, `1.10` to `1.65 m` for a mixed timber fence, `1.25` to `1.80 m` for a hedge, and `1.45` to `1.90 m` for side masonry. | `ENV-005` |
| A pedestrian opening panel and a side-passage opening panel are separate assemblies. The pedestrian panel serves a path beside, never inside, the driveway. | `ENV-003` |
| The side-passage panel spans the usable passage: a framed panel of about `1.0 m` by `1.95 m` plus fixed infill across the remaining width, derived from the house-to-lot-edge distance rather than from a narrower path box. | `ENV-003` |
| A topology that names a driveway admits exactly two independently hinged vehicle panels spanning the complete drive opening, with at least `0.20 m` clearance each side of the selected vehicle. A missing panel or a narrow opening is refused. | `ENV-003` |
| An opening panel is built from stiles, rails, and bounded bars or boards. An opaque slab hidden behind a decorative frame is refused. | `ENV-010` |
| Every usable panel keeps its hinge edge, current and maximum opening angle, its complete moving assembly, and a conservative motion envelope. A blocked party-wall strip is never presented as an operable panel. | `ENV-010` |
| Ironwork above a low plinth terminates `0.20 m` above the pedestrian panel envelope, so the visible edge matches the complete panel rather than an internal height tag. | `ENV-010` |
| Joined edge segments share one sampled height and one terrain-aware top datum, and extend down to the scene datum below their visible height, so a graded job site cannot expose a floating lower edge. | `ENV-013` |
| Steps, stairs, and landings join real vertical extent bands. A path joins an opening panel to a door threshold. A required access keeps the robot's clearance. | `ENV-002` |
| Plants, planters, and loose front objects are `DYNAMIC_RIGID` where they can be pushed, not fixed scenery. | `ENV-013` |
| The front route starts at a qualified spawn, reaches at least two approach poses, and ends at a safe pose inside the region. | `ENV-002` |

## Acceptance

### A nominal front access is executable

- Given a flat or supported frontage with a compiled front elevation,
- when the scene is compiled,
- then at least one spawn candidate is qualified, one default is named, and a
  valid route connects it to two approach poses and a safe retreat.

### A driveway names two complete vehicle panels

- Given a topology that names a driveway,
- when the frontage is compiled,
- then exactly two independently hinged vehicle panels span the opening, each
  side of the selected vehicle keeps `0.20 m` clearance, and the opening panels
  and the edge members share one plane.

### A narrowed passage still closes

- Given a route variant that narrows the side passage,
- when the frontage and the side panel are compiled,
- then the panel and its fixed infill still span the physical passage, with no
  unmodelled strip and no freestanding open panel.

### A silent blockage is refused

- Given a valid garden,
- when a placement blocks an access connection without declaring it,
- then validation refuses the scene and names the placement and the connection.

## Out of scope

- Motorising an opening panel, and simulating its friction or contact.
- Vehicle dynamics, parking behaviour, and traffic.
- Garden design taste beyond the reviewed frontage families.
