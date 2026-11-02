# Interior dressing data models

## Models

### Interior members as `SceneObject`

Interior dressing produces no new data model. Each member is a `SceneObject`
with a stable semantic id, the `KINEMATIC_VISUAL` role, the
`interior-background` tag, a parent that is its room or its house, and one of
four types:

| Type | Members |
| --- | --- |
| `INTERIOR_BACKDROP` | floors, ceilings, storey separation, opposite and partition walls |
| `CURTAIN` | one curtain per opening, in a seeded arrangement |
| `LAMP` | one hanging or ceiling lamp per storey and elevation |
| `INTERIOR_DECOR` | tables, chairs, sofas, shelving, radiators, plants |

Each member keeps a box geometry with metric bounds, a fixed pose, and an
`INTERIOR_PAINT`, `TEXTILE`, `CERAMIC`, `WARM_LIGHT`, or `TIMBER` material.

Invariants: the role is `KINEMATIC_VISUAL`; bounds stay inside the exterior
shell; the pose never changes after compilation; the tag selects the members the
validator checks.

### Room shell

The shell is the set of closure members for one storey: a floor closure, a
ceiling closure, and the walls that terminate a sightline. The shell is inset
from the exterior wall so curtains and radiators clear sills, frames, and wall
members.

Invariants: the closure depth reaches the full camera-visible depth; a storey
separation exists exactly between two storeys; a single-storey house has no
upper closure.

### Curtain arrangement

A curtain carries its opening, its storey, its elevation, its seeded
arrangement, its attachment height, and its clearance behind the pane. The
arrangements are `open`, `partly-drawn`, `closed`, `tied`, and `bare`.

Invariants: the arrangement is one of the five; a closed curtain does not touch
the glass; a bathroom aperture is never given an ordinary curtain.

### Interior background validation

Validation answers one question per member: is it inside the shell, behind the
pane, outside the task region, visual-only, and parented to something real. It
refuses with a stable reason that names the member and the exterior scene object
it would touch.

## Enums

The interior member kinds: `INTERIOR_BACKDROP`, `CURTAIN`, `LAMP`,
`INTERIOR_DECOR`.

The curtain arrangements: `open`, `partly-drawn`, `closed`, `tied`, `bare`.

`SurfaceMaterial` values used here: `INTERIOR_PAINT`, `TEXTILE`, `CERAMIC`,
`WARM_LIGHT`, `TIMBER`.

## Invariants

- Presence, variant, transform, material, light, detail level, and ids are all
  seeded, so one seed gives one room.
- No interior member carries collision, contact, or a constraint.
- The exterior job specification is computed before dressing and is unchanged by
  it.
- A sightline is closed by geometry of the same house and storey, never by a
  member borrowed from a neighbour.
