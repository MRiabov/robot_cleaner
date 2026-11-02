# Openings data models

## Models

### `ResidentialPaneSurface`

The cleanable truth of one pane.

| Field | Unit | Meaning |
| --- | --- | --- |
| `pane_id` | — | stable id of the pane |
| `window_id` | — | the window assembly that owns it |
| `facade_id` | — | the front, rear, or side elevation that owns the window |
| `pane_surface_boundary` | — | `PaneSurfaceBoundary`: outline, transform, outward normal |
| `approach_vector` | unit vector | the direction a cleaning head approaches from |
| `cleanability` | — | the scene's intent: `CLEANABLE`, `MANUAL`, `NON_TARGET`; never a reachability claim |

Invariants: the pane outline names the same pane; the normal and the approach
vector are unit length; their dot product is `1` within `1e-6`, so an approach
can never point into the glass; and one pane surface exists per cleanable pane.

### `PaneSurfaceBoundary`

The pane outline and its pose: the pane id, the outline vertices in pane-local
metres, the transform into the job site frame, and the outward normal.

### `ResidentialPaneSoiling`

| Field | Unit | Meaning |
| --- | --- | --- |
| `generation_seed` | — | seed that produced the pattern |
| `pane_id`, `window_id` | — | the soiled pane and its window |
| `soiling_class` | — | `LIGHT_FILM`, `MODERATE_FILM`, `HEAVY_FILM`, `ADHERED_SPOT` |
| `severity` | `0` to `1` | how heavy the film is |
| `regions` | pane-local `u`/`v` fractions | one or more soiled boxes |
| `extra_pass_count` | `1` or `2` | expected extra cleaning passes |
| `extra_scrub_required` | — | true exactly for an adhered spot |
| `visual_object_ids` | — | the visual members that carry the pattern |

Invariants: a region is non-degenerate and covers at most `0.25` of the pane; a
pane is soiled once; each visual member belongs to that pane; an adhered spot
has one visual member per region and requires extra scrub; the labels are
evaluator truth and never reach a policy observation.

### `RectangularGrid`

The partition of one clear opening: `cells`, `mullions`, and `transoms`.

| Field | Unit | Meaning |
| --- | --- | --- |
| cells | metres | one entry per pane: row, column, centre `u`/`v`, width, height |
| mullions | metres | centre of each vertical member |
| transoms | metres | centre of each horizontal member |

Invariants: weights are positive; the available span after the members is
positive; cells and members exactly fill the clear opening.

### Door opening panel profile and arrangement

A door opening panel is a rectangle of parts whose coordinates are fractions of
the panel. Each part carries its suffix, its role (`solid` or `glazing`), its
centre and size as fractions of the panel, and its material. An arrangement
places one or two panels in an aperture and keeps the outward offset of each.

Invariants: the first part is the solid primary part at the bottom of the panel;
parts stay inside the panel; there is at least one glazed part; no solid part
overlaps a glazed part.

## Enums

`PaneCleanability` — `CLEANABLE` when the job expects the robot to attempt the
pane, `MANUAL` when a person is expected to clean it, and `NON_TARGET` when it
lies outside the job. The value is scene intent, not reachability.

`PaneSoilingClass` — `LIGHT_FILM`, `MODERATE_FILM`, `HEAVY_FILM`,
`ADHERED_SPOT`.

Door profile ids — `paired-upper-lights`, `full-light`, `narrow-side-light`.
Door arrangement ids — `single-hinged`, `french-pair`, `sliding-patio`.

`SceneObjectKind` values owned here: `DOOR`, `PANE`, `WINDOW_FRAME`,
`WINDOW_SILL`, `BAY`, `PORCH`, `PANE_SOILING`.

## Invariants

- A pane surface exists only for a pane that exists, and every target pane has
  one.
- `cleanability` is set from the pane's structural class at generation. It is
  never derived from the robot's reach or from a legacy `reachable` tag; a
  target pane stays `CLEANABLE` when the policy later finds no working position
  for it.
- An opening's members and panes fill the declared clear opening; a gap or an
  overlap is a refusal, not a tolerance.
- A rear aperture clears the side walls of an attached rear extension. The
  aperture keeps whichever side of the extension it mostly belongs to - the
  exposed wall beside it or the cavity inside it - and keeps a reveal clear of
  the wall, so no frame, sill, lintel, or pane enters solid brick.
- Soiling never changes pane geometry, cleanability, or the target count.
- The scene's semantic ids are unique, so two openings cannot own one member.
