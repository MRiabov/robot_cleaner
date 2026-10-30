# House structure requirements

## Outcome

Every scene contains a building that a reviewer recognises as the form it claims
to be, whose walls are open where an aperture is declared, whose roof closes
over the walls it belongs to, whose extensions attach, and whose neighbouring
shells are finished rather than blank.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| Four settlement forms are supported, and each one changes physical wall sharing, width, storeys, roof, and placement rather than a label. | `ENV-005`, `ENV-006` |
| Every declared aperture is a real hole. No solid wall, slab, or backing member occupies the opening volume. | `ENV-001` |
| Front, side, and rear walls are foundation-connected and bound to the terrain datum, and the foundation is level or stepped. | `ENV-013` |
| Pitched, hipped, and bounded flat roofs are supported where declared. A gable end is a closed vertical triangle, hip roofs keep a finite ridge, and a chimney penetrates its own roof plane. | `ENV-010` |
| Fascia, soffit, gutters, and downpipes follow real roof and wall edges; a gutter or downpipe that floats away from its edge is refused. | `ENV-010` |
| A rear or side extension attaches to the house, is closed by its own roof, and carries profile-driven apertures: one glazed garden door plus three windows for an ordinary extension, five windows plus the door for a wide or multi-glazed one. | `ENV-005` |
| Extension windows and doors are validated together for wall containment and mutual overlap. An aperture that overlaps its neighbour or leaves its wall is refused. | `ENV-008` |
| A visible adjoining house carries its own front and rear apertures and entrance under its own ownership; it is never a blank box. | `ENV-010` |
| Storeys are modelled: multi-storey houses separate floors and ceilings, and a raised or lower ground floor keeps one finished-floor datum shared with its openings. | `ENV-001` |
| The property owner's house uses a `300 mm` exterior wall assembly, so a recessed frame and a projecting sill have room inside the wall depth. | `ENV-010` |
| Door glazing and bathroom glazing are seeded choices on the exterior shell, and the seeded choice changes appearance without changing pane truth. | `ENV-006` |
| The house is one single-parent aggregate rooted at `house.main`; every member names its owner, and no member is owned twice. | `ENV-001` |

## Acceptance

### Four settlement forms are recognisable

- Given the four fixed settlement forms at fixed seeds,
- when the scene is rendered from the front, the rear, and an oblique view,
- then wall sharing, storey count, roof form, and footprint differ between them,
  and the party wall of a terrace or semi-detached house is present in geometry.

### A blank wall behind an aperture is refused

- Given a valid house with a front window,
- when a mutation fills the opening volume with wall or with an opaque panel,
- then validation refuses the scene and names the wall and the opening.

### An extension with one window is refused

- Given a wide or multi-glazed extension profile,
- when the extension is compiled,
- then its five windows and one glazed door exist and are contained by the
  extension wall, and a variant that emits only one window fails the same check.

### An extension roof clears the sills it covers

- Given an extension whose roof edge rises into an upper rear sill,
- when the extension is compiled,
- then the roof edge is lowered, the sill is raised, or the scene is refused
  with the conflicting pair named.

## Out of scope

- Interior floor plans beyond the rooms needed behind glazing
  ([interior-dressing](../interior-dressing/README.md)).
- Structural engineering, thermal performance, and material quantities.
- Heritage or conservation constraints on a real building.
