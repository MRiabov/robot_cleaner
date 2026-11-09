# Openings requirements

## Outcome

A scene's doors and windows are real assemblies at the right scale, each with a
frame, a real opening, and a cleanable pane whose geometry the policy and the
evaluator can both read. A reviewer can see what the brush has to reach and what
it has to get past.

## Requirements

| Requirement                                                                                                                                                                                                                         | Anchored in |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| Entrance, side, and rear doors are separate assemblies with their own frames, thresholds, and glazing; a threshold touches its door and exposes a stable join for the access geometry.                                              | `ENV-001`   |
| Each rectangular window partitions its clear opening into cells by positive row and column weights, so an off-centre mullion is a physical member rather than an equal-cell default.                                                | `ENV-006`   |
| Irish-family windows use unequal subdivisions: a full-height `68/32` split, three-light groups, picture panes with narrow sidelights, four-light groups, two-part sashes, toplights over a pair, and two- or three-row assemblies.  | `ENV-005`   |
| A door opening panel is assembled from solid and glazed parts that do not overlap, and no opaque member sits behind a glazing rectangle.                                                                                            | `ENV-010`   |
| The reviewed door profiles are a paired-upper-light entrance, a full-light rear garden door, and an asymmetric narrow-light side door. Glazed rear-extension access uses the full-light profile as a paired or sliding arrangement. | `ENV-005`   |
| Every cleanable pane has one exact pane-local outline, one rigid transform into the job site frame, one outward unit normal, and one approach vector parallel to it and pointing away from the wall.                                | `ENV-001`   |
| A pane names one existing pane, one existing window, and one existing front elevation. A pane is never selected from a tag or a legacy reachability flag alone.                                                                     | `ENV-006`   |
| Panes and frame members close the declared clear opening within tolerance, the glass is seated inside its frame's depth, and no pane overlaps a member or a solid wall.                                                                  | `ENV-010`   |
| Window sills project past the wall and span the complete recessed frame depth, so no wall strip shows below the frame in an oblique view.                                                                                           | `ENV-010`   |
| A rectangular bay replaces the ordinary window at its backing aperture, is contained by the front elevation and inside its lateral bounds, and leaves a visible corner reveal.                                                      | `ENV-010`   |
| A rear aperture clear of an attached rear extension keeps a reveal of clear wall from the extension's faces, so no frame, sill, lintel, or pane enters solid brick; a flank too narrow to build on carries no aperture. | `ENV-010`   |
| Porches and canopies sit over a supported entrance and clear the window assemblies beside them.                                                                                                                                     | `ENV-010`   |
| Pane soiling is generated as pane-local regions of at most `25 %` of the pane, recording seed, class, severity, expected extra passes, and whether extra scrub is expected; the labels stay outside the policy's view.              | `ENV-007`   |
| The nominal integrated house exposes at least two target windows and four cleanable panes without a hand-authored reachability flag.                                                                                                | `ENV-002`   |
| A pane's cleanability is scene intent, not reachability: a target pane is `CLEANABLE` whether or not a working position exists, and a pane a person must clean is `MANUAL` before the run.                                            | `ENV-004`   |

## Acceptance

### Every pane closes its opening

- Given a front window with three cells,
- when the scene is compiled,
- then each cell is one pane with a unit normal, the panes plus the members
  cover the clear opening within the recorded tolerance, and each pane's depth
  range lies inside its frame's depth range, so no slot shows between the glass
  and the frame at a corner.

### An unequal split stays unequal

- Given an ordinary left and right window pair,
- when the frame graph is compiled,
- then each opening has one full-height wide cell and one narrow cell in
  `68/32`, the mullion sits off centre, and the narrow side mirrors across the
  pair.

### A rear window clears the attached extension

- Given a house with an attached rear extension standing in front of the rear
  elevation,
- when the rear elevation's windows are compiled,
- then each window keeps a reveal of clear wall from the extension's side walls,
  its frame, sill, lintel, and panes stay out of solid brick, and a flank too
  narrow to build a window on carries none.

### A pane outside its wall is refused

- Given a valid house,
- when a pane loses its window owner, its normal is reversed, or its outline
  moves into a frame or into solid wall,
- then validation refuses the scene with the pane and the wall named.

### A door does not hide a slab behind its glass

- Given a glazed door,
- when the opening panel is compiled,
- then no solid part overlaps a glazing rectangle in the panel plane, the
  glazing sits inside the opening panel's own depth range so the panel holds
  it, and the scene behind the glass is visible.

## Out of scope

- Non-rectangular and multi-plane window forms, which
  [glazing](../glazing/README.md) owns.
- Opening or closing a door during a job.
- Cleaning an open door panel or an open window section.
- Real dirt-removal physics; soiling is appearance and the job specification
  only.
