# Interior dressing decisions

Numbered decisions owned by the interior-dressing feature. The entry format is
in [the docs conventions](../../../../docs-conventions.md#decisions).

### 01. Interior dress is visual-only geometry behind the shell

**Decided:** curtains, lamps, furniture, and room closures are real 3D members
with stable ids, placed behind the inner pane plane, enclosed by the exterior
shell, and materialised as `KINEMATIC_VISUAL`. If separation cannot be proven,
the scene is refused rather than the member silently losing collision.

**Why:** a cleaning-head camera looks through the glass at close range, so a
photograph on the pane or a flat card behind it reads as a fake at that
distance, and a collision-free member the robot could reach would be a safety
hole.

**Rejected:** an image pasted onto the glass, one black box inside the building,
and a separately drawn illustration, all of which show a room in one view and
nothing in the next.

2026-10-30

### 02. A curtain is geometry, not a glazing condition

**Decided:** a curtain is its own member with its own arrangement. It never
changes the glazing class, the pane geometry, the cleanability, or the exterior
cleaning condition.

**Why:** a curtain treated as a glazing condition would leak into pane truth and
change what the job counts for a purely visual choice.

**Rejected:** recording a curtained pane as a different glazing type or as an
obstructed pane.

2026-10-30

## Open questions

- Interior dress is real geometry for one camera at close range. Is the cost of
  per-pane furnished rooms worth what a review sees through the glass, or is a
  smaller set of rooms enough?
