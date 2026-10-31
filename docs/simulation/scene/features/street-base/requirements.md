# Street base requirements

## Outcome

The robot arrives at a plausible street, crosses a real kerb and footpath, and
reaches the property owner's entrance over ground that belongs to one height
map. Public ground and private ground are separate in ownership and continuous
in elevation.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| The road, footpath, verge, kerb, and driveway crossing are regions and members of the one terrain height map. None of them is a raised slab, a separate terrain body, or a ground plane. | `ENV-013` |
| The road is the base datum. The house pad sits at `base_height + signed_house_offset`, and the frontage geometry joins the two without a crack, a false ramp, or an unexplained overlap. | `ENV-013` |
| The road, footpath, verge, kerb, and drain carry their own material, and the material is a rendering and naming choice rather than a support authority. | `ENV-013` |
| Every topology declares road width, footpath width, verge width, kerb width, and the drive variant, and those values change the compiled geometry. | `ENV-006` |
| A topology without a driveway still reaches the entrance over a public footpath; the entrance path is never cut off from the street. | `ENV-002` |
| A driveway crossing interrupts the kerb and the footpath rather than replacing them, and the kerb is split around it. | `ENV-013` |
| Drains and gratings appear where selected, are collidable members, and never sit below the terrain as an invisible void. | `ENV-005` |
| The foundation slab is attached to the terrain datum, is level or stepped, and is owned by the house rather than the public ground. | `ENV-013` |
| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-011` |

## Acceptance

### The street reaches the entrance

- Given a topology without a driveway,
- when the scene is compiled,
- then a continuous public footpath runs along the frontage to the entrance
  path, the entrance path meets it at the recorded anchor, and the route from
  the street into the lot stays connected.

### The kerb is split around the crossing

- Given a topology with a single driveway,
- when the scene is compiled,
- then the kerb exists on both sides of the crossing with the driveway between
  the two segments, and no kerb member passes through the crossing.

### A missing access member is refused

- Given a valid scene,
- when a mutation removes the public footpath or the entrance path while the
  topology still requires access,
- then export refuses the scene with the missing member named, before any
  backend call.

### Ownership stays distinct

- Given any generated frontage,
- when bounds are compared,
- then public ground and the property owner's lot do not claim the same
  footprint, and the work region stops at the lot.

## Out of scope

- Traffic, vehicles in motion, road markings beyond the reviewed street
  sections, and pedestrian behaviour.
- Public-road cleaning, municipal drainage design, and road repair.
- A second ground description for the public road.
