# Glazing requirements

## Outcome

The glass in a scene is coherent with the opening that carries it: a shaped or
projected window keeps an exact pane outline and a real outward normal, a
physical bar splits the cleanable area, a decorative bar does not, and an open
section is visibly open without leaving a second pane underneath it.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| Supported opening forms are arched or segmental, circular or elliptical, triangular or gable, trapezoidal, and rectangular, each with its own exact pane outline rather than a rectangle that contains it. | `ENV-010` |
| Unequal, transom or fanlight, picture-surround, and irregular subdivisions are supported, and a multi-plane assembly keeps a separate outline, transform, and normal per pane. | `ENV-010` |
| Angled, box, and bow bays, corner and oriel windows, dormers, clerestories, and above-extension glazing are supported where a profile declares them. | `ENV-005` |
| A multi-plane assembly closes its own joints: panes are sized from the members that carry them, a pitched roof starts on its eave member and stops at its ridge member, and no pane edge is left short of a member. | `ENV-010` |
| Glass that names no material is drawn translucent, so a glazed roof or wall carries framing that reads at every camera; a pane with no member against it is indistinguishable from an opening. | `ENV-006` |
| A canted bay is aligned to an existing aperture, is contained by the front elevation with a `0.5` to `0.7 m` corner reveal, has exact `45`-degree return walls, and is closed by a flat cap on a grounded base. The ordinary window at its backing aperture is replaced, not hidden. | `ENV-010` |
| A one-storey bay has three window faces; a two-storey bay repeats the three window faces at the upper level for six panes. A zero, over-height, or above-house storey count is refused. | `ENV-005` |
| A fixed section and an open casement, awning, or vertical sash keep one stable pane id: the open section replaces the closed pane and is never drawn as a second panel over intact glass. | `ENV-010` |
| Hinged sections stay within their declared mechanism limit and a hard `90`-degree ceiling; a vertical sash keeps upward travel in metres and no rotation. | `ENV-004` |
| Hinged sections sit on an outward track wholly ahead of the fixed frame, with a four-sided rebate showing where the section seats when closed. | `ENV-010` |
| Every open section carries at least two attached hardware members, and a missing hardware reference is refused. | `ENV-010` |
| A window assembly containing an open section leaves the cleaning target set and is labelled `do-not-clean`. | `ENV-004` |
| An exterior member that projects past the glass is physical and splits the cleanable region after the cleaning-head clearance; a residual region too narrow for the head is a scene-declared manual region or a rule-named best-effort region; the policy's window face workability predicate, not the scene, decides whether the window face is attempted. | `ENV-004` |
| A bar applied to the outside of the pane is physical and splits the pane. Bars between the glass sheets and printed grids are visual-only members that never create a pane or an obstacle. | `ENV-004` |
| An unsupported or unsafe combination is refused with a stable reason; it is never simplified to a rectangle. | `ENV-008` |

| Privacy glazing on a bathroom or door pane changes appearance only: the pane
stays `GLASS`, keeps its cleanability, and keeps its place in the job
specification. | `ENV-006` |

## Acceptance

### A canted bay keeps three exact window faces

- Given a profile with a one-storey canted bay,
- when the bay is compiled and rendered,
- then three window faces exist, the return walls and side panes are at exact
  `45` degrees, the cap is flat, the base is grounded, and the backing aperture
  holds no second window.

### An open section replaces its pane

- Given a window with a side-hung section,
- when the section is opened,
- then the same pane id is rotated, its two stays follow it, no clipped closed
  pane remains under it, and the assembly is outside the cleaning target set.

### A decorative bar does not split the pane

- Given a fixed picture window with between-glass Georgian bars,
- when the window is compiled and rendered,
- then the bars are visible, carry stable ids, are visual-only in the collision
  pass, and the pane stays one cleanable region.

### A glazed extension closes its own joints

- Given a profile with a rear glazed extension,
- when it is compiled and rendered,
- then every pane edge lands on a mullion, eave, rake, or ridge member, the two
  pitched roof panes start on the eave member and stop inside the ridge cap, and
  the gable pane closes the outer face, so no strip of sky shows between them.

### An unsupported form is refused

- Given a request for a form the grammar does not support, or a bay with a
  storey count above the house,
- when the scene is compiled,
- then it is refused with a stable reason and never becomes a rectangle or a
  smaller bay.

## Out of scope

- Dynamic joints, friction, and force simulation for an opening section.
- Cleaning an open or moving section.
- Tilt-and-turn, bottom-hung hopper, pivot, louvre, rooflight, and folding
  systems.
- Real glass refraction, coatings, or calibrated optical properties.
