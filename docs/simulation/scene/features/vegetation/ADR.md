# Vegetation decisions

Numbered decisions owned by the vegetation feature. The entry format is in [the
docs conventions](../../../../docs-conventions.md#decisions).

### 01. One conservative box is the collision authority for planting

**Decided:** a reachable shrub or hedge exports one oriented box with the
`STATIC_COLLIDABLE` role. Imported foliage drawn inside it is `KINEMATIC_VISUAL`
and carries no collision, contact, or constraint geometry.

**Why:** a branch-level or leaf-level collision description is a botanical
simulation the P0 scene does not have, and a review must still be able to say
which member stops the robot.

**Rejected:** colliding the decimated foliage mesh, which is expensive, unstable
under contact, and changes with every art revision.

2026-10-30

### 02. A hedge cap is attached to its wall, not re-grounded

**Decided:** a hedge cap on a low wall takes the wall's top datum as its
support. It is never re-grounded onto the terrain under the wall.

**Why:** re-grounding sinks the cap into the wall and leaves a review defect
that looks like a floating hedge rather than a support error.

**Rejected:** one support rule for all planting, which cannot express the
difference between ground planting and planting on a structure.

2026-10-30

## Open questions

- [01](#01-one-conservative-box-is-the-collision-authority-for-planting) gives
  one box per shrub or hedge. Above what size does a single box stop being a
  fair obstacle and start hiding a gap the robot could pass?
