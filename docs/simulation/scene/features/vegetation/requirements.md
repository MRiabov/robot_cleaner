# Vegetation requirements

## Outcome

A generated job site has planting that a reviewer recognises and that the robot
has to reckon with: grounded trunks, plausible crowns, readable hedges,
separately identifiable roots and branches, and a recorded effect on at least
one route, support, base pose, or mast clearance.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| Mature trees, young trees, shrubs, topiary, hedges, plants, and planters are generated at low resolution and stay recognisable as their form. | `ENV-005` |
| One tree is one assembly whose roots, trunk, branches, and canopy have separate stable ids and separate task meaning, even though they belong to one aggregate. | `ENV-001` |
| Every tree is grounded on the support that owns it. A trunk that floats, leaves its region, or intersects a building without intent is refused. | `ENV-013` |
| At least one fixed case changes route, support, base-pose, or mast-clearance truth through a declared root or branch envelope, without sealing every nominal access. | `ENV-003`, `ENV-005` |
| Planting that touches the task interaction region is `STATIC_COLLIDABLE`; planting proven entirely outside every normal, fault, recovery, and task envelope may be `KINEMATIC_VISUAL`. | `ENV-013` |
| Reachable shrubs and hedges are one conservative collidable box per semantic instance. Imported foliage drawn inside that box is visual-only and never becomes the collision authority. | `ENV-001` |
| A hedge run follows a real wall or fence along the job site edge, keeps its own grounded members, and leaves a deliberate gap where access passes. | `ENV-005` |
| A hedge cap on a low wall is attached to the wall top; it is never re-grounded onto the terrain below the wall. | `ENV-010` |
| A side passage keeps at least `1.8 m` of clear width beside every hedge proxy, including beside a passage protrusion. | `ENV-003` |
| Root-area exclusions and optional local root-driven relief are part of the job specification, so a route or support answer can name the root that changed it. | `ENV-007` |
| Distant context vegetation renders with stable semantic identity and contributes no collision, contact, or constraint. | `ENV-010` |
| A required planting element that cannot be placed is refused with a stable reason before any backend call. | `ENV-008` |

## Acceptance

### A root envelope changes the route

- Given a fixed supported front garden with a reachable front task,
- when a mature tree with a declared root envelope is compiled,
- then the compiled front route differs from the same scene without the root
  envelope, and the nominal access plan stays executable.

### Distant planting is drawn only

- Given planting entirely outside every interaction envelope,
- when the scene is loaded,
- then it renders with stable semantic identity and carries no collision,
  contact, or constraint.

### A floating tree is refused

- Given a valid job site,
- when a trunk is lifted off its support, leaves its region, or crosses a
  building without intent,
- then validation refuses the scene with the tree and its owning region named.

### A hedge does not close the side passage

- Given a job site with a side passage,
- when the neighbour-edge hedge runs are compiled,
- then the runs follow the wall with a deliberate gap, and at least `1.8 m` of
  passage width stays clear of every hedge proxy.

## Out of scope

- Wind, foliage, branch, or root deformation, and botanical growth.
- Cutting, pruning, or felling.
- Deleting planting as a side effect of optimisation.
- Estimating a species or a health condition.
