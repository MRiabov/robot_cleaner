# Interior dressing requirements

## Outcome

Every review-visible transparent pane either reveals a plausible, correctly
scaled room, or records a deliberate view to something other than an interior.
No ordinary house window shows sky, a neighbouring building, or the opposite
elevation through an empty shell.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| Every review-visible transparent exterior pane has a plausible bounded interior sightline, or a recorded exterior-to-exterior view such as a conservatory. | `ENV-010` |
| Visible room depth is complete: floor, ceiling, storey separation, and the internal or opposite walls that terminate front, rear, and side sightlines. | `ENV-010` |
| Storey separation is level-aware, so one transparent opening never reveals an undivided multi-storey void, and a single-storey house gains no phantom upper floor. | `ENV-010` |
| Curtains are geometry behind the glazing, with believable attachment and clearance, in open, partly drawn, closed, tied, and bare arrangements. | `ENV-010` |
| At least one lamp family and a bounded furniture set are present: tables, chairs, sofas, shelving, radiators, and interior plants. | `ENV-005` |
| Every interior member sits behind the inner pane plane with positive validated separation, and none intersects glass, frames, reveals, exterior walls, floors, roofs, or another member unintentionally. | `ENV-010` |
| Every interior member is enclosed behind the exterior shell, lies outside the task interaction region, keeps a fixed pose, and is `KINEMATIC_VISUAL`. | `ENV-013` |
| Curtain and interior-light choices may change appearance only. Pane transforms, cleanable regions, collision roles, routes, cleaning bases, target counts, and expected outcomes stay identical. | `ENV-006` |
| A fixed seed reproduces the same presence, variant, transform, material, light, detail level, and semantic ids. | `ENV-008` |
| A curtain intersecting a pane, a ceiling crossing an opening, an unclosed ordinary sightline, or a member inside the task region is refused with a stable reason. | `ENV-008` |
| A bathroom aperture keeps its privacy glazing and receives no ordinary curtain. | `ENV-010` |
| The accepted render profiles use the same accepted catalogue with profile-appropriate detail levels; a debug fixture never enters an accepted scene. | `ENV-009` |

## Acceptance

### A pane reveals a room, not a void

- Given a fixed multi-storey scene with clear exterior glazing,
- when the render profile produces the front elevation, oblique, robot-height,
  and cleaning-head views,
- then inspected panes show correctly scaled curtains, a complete room volume,
  storey-aware floors and ceilings, a lamp, and furniture, and the glass stays
  visibly transparent.

### Two scenes that differ only in dressing keep the same job

- Given two manifests that differ only in seeded curtain, lamp, decor, or
  interior-light choices,
- when both are compiled,
- then their pane transforms, cleanable regions, routes, cleaning bases, target
  counts, and expected outcomes are identical.

### An unclosed sightline is refused

- Given an ordinary house window with no closure behind it,
- when the scene is compiled,
- then it is refused with a stable reason rather than shipped with a view to the
  sky.

### Dressing never becomes reachable

- Given a background member that touches the task interaction region,
- when the scene is compiled,
- then it is refused, and it is never a collision-free member the robot could
  drive through.

## Out of scope

- Detailed floor plans, staircases, fitted kitchens, and bedrooms.
- Occupants, indoor navigation, and interior collision truth.
- Interior-window cleaning and indoor cleaning.
- Acoustic background noise, sensor noise, and calibrated indoor lighting.
- Replacing geometry with a photograph pasted onto the glass.
