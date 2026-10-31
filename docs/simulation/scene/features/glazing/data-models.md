# Glazing data models

## Models

### `OperableWindowState`

One open pane section and everything needed to move it.

| Field | Unit | Meaning |
| --- | --- | --- |
| `window_id`, `pane_id` | — | the assembly and the single pane it replaces |
| `style` | — | `SIDE_HUNG_CASEMENT`, `TOP_HUNG_AWNING`, `VERTICAL_SLIDING_SASH` |
| `hinge_edge` | — | `LEFT`, `RIGHT`, `TOP`; absent for a sash |
| `opening_angle_deg` | degrees | current rotation, `0` to `90` |
| `maximum_opening_angle_deg` | degrees | declared limit, at most `90` |
| `travel_m` | metres | upward sash travel |
| `maximum_travel_m` | metres | declared sash limit |
| `motion_envelope` | — | `OrientedBox` swept by the moving section |
| `hardware_ids` | — | at least two attached stays or balance channels |

Invariants: a sash declares travel and no rotation; a hinged section declares an
angle and no travel; a top-hung section hinges on `TOP`; a side-hung section
hinges on `LEFT` or `RIGHT`; the current value never exceeds its limit.

### `PolygonPaneGeometry`

One bounded vertical pane with an exact non-rectangular outline.

| Field | Unit | Meaning |
| --- | --- | --- |
| `center_x_m`, `center_y_m`, `center_z_m` | metres | the pane centre in the job site frame |
| `vertices_xz_m` | pane-local metres | the outline points, at least three |
| `thickness_m` | metres | extruded thickness |
| `yaw_deg` | degrees | rotation of the pane about the vertical axis |

Invariants: the outline is a simple closed polygon; the shape is extruded in the
pane plane, so a circle or an arch is never claimed as a rectangular collision
proxy.

### Decorative grid members

A between-glass or printed bar is a `SceneObject` of visual-only role, parented
to its pane's window, with a stable id. It carries no pane surface and no
collision.

Invariants: a visual bar never creates a cleanable region, never changes a pane
outline, and never appears in the collision pass.

## Enums

`WindowOperatingStyle` — `SIDE_HUNG_CASEMENT`, `TOP_HUNG_AWNING`,
`VERTICAL_SLIDING_SASH`.

`WindowHingeEdge` — `LEFT`, `RIGHT`, `TOP`.

`SurfaceMaterial` values used here: `GLASS`, `UPVC`, `TIMBER`, `METAL`.

## Invariants

- One pane id per pane through every condition: closed, open, obstructed, or
  non-target. An open section never introduces a second id for the same glass.
- The motion envelope is derived from the section's transforms, never assumed
  from a simulator sweep.
- A pane that cannot be reached by the cleaning head is recorded as `MANUAL` or
  `NON_TARGET`, never silently dropped.
- A window with an open section and a window with a target pane are disjoint in
  the job specification.
