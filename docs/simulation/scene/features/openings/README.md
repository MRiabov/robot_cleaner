# Openings

The holes in the shell and the assemblies that fill them: entrance, side, and
rear doors with their frames, thresholds, and glazing; rectangular windows with
outer frames, mullions, transoms, and panes; reveals, sills, and lintels;
rectangular bays; and porches or canopies over a supported entrance.

## What this is

Openings owns the aperture and everything that makes it a window or a door, and
it owns the cleanable truth of each pane: one exact pane surface with a job site
transform, an outward normal, an approach direction, its owning window and front
elevation, and its cleanability. One pane is one cleanable rectangle, so a
physical divider creates two panes.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Glazing](../glazing/README.md): glass, subdivision, projections, and
  operating sections.
- [House structure](../house-structure/README.md): the wall an opening sits in.

## Consumes

| Data model | Producer |
| --- | --- |
| house shell and aperture planes | [house structure](../house-structure/README.md) |
| `SurfaceMaterial` | `src/robot_cleaner/simulation/scene/infrastructure/materials.py` |
| `PaneSurfaceBoundary` | `src/robot_cleaner/simulation/scene/features/openings/surfaces.py` |
| `PanePoint` | [cleaning](../../../../policy/features/cleaning/data-models.md) |

## Owns

- doors, thresholds, rectangular windows, frames, reveals, sills, lintels,
  rectangular bays, porches, and canopies;
- the door opening panel profiles and the arrangements they form;
- one pane surface per pane, and the pane soiling truth attached to it;
- the front-elevation and window ownership every pane names.
