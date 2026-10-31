# Glazing

The glass and the assemblies that carry it: pane topology, subdivision, glazing
type, projection, opening sections, and the reachable pane surfaces. This is
where a window stops being a rectangle and becomes an arched, projected, angled,
or multi-plane assembly.

## What this is

Glazing owns the forms that a rectangular opening cannot express: shaped panes,
canted, box, and bow bays, corner and oriel windows, dormers, clerestories,
conservatory glazing, true divided lights, applied decorative bars,
between-glass bars, printed grids, and the operating sections that open. It
keeps one stable pane id through all of them, and it decides what the brush can
reach. `behaviour.md` does not apply: a window section is scene content whose
condition is recorded as data, and the runtime never commands it.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Openings](../openings/README.md): the aperture, frame, and pane surface.
- [Interior dressing](../interior-dressing/README.md): what is behind the glass.

## Consumes

| Data model | Producer |
| --- | --- |
| `ResidentialPaneSurface`, `PaneCleanability` | [openings](../openings/data-models.md) |
| house shell profile and apertures | [house structure](../house-structure/README.md) |
| `OrientedBox` | [shared geometry primitives](../../../../shared/geometry/primitives/README.md) |

## Owns

- pane topology and subdivision for shaped, projected, and multi-plane windows;
- bays, dormers, clerestories, corner windows, and conservatory glazing;
- operating sections and their motion envelopes;
- decorative bars, and which of them are physical;
- the non-target and do-not-clean decisions that follow from an open section.
