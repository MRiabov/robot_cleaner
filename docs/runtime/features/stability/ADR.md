# Stability decisions

Numbered decisions owned by the stability feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 0001. Stability is a signed moment about every support edge

**Decided:** the stability margin is the least restoring moment about any edge
of the support polygon, minus the configured minimum, in N·m. The robot ground
frame is +X forward, +Y left, +Z up, and the convex hull orders the support
points counter-clockwise. Wind is a horizontal force at the estimated mast
centre of mass; slope rotates gravity in the same frame. A negative margin
rejects the actuator command.

**Why:** every edge is evaluated, the limiting edge and its sign are testable,
and wind height, mass, slope, and support geometry enter one calculation that
does not depend on the simulator.

**Rejected:** centre-of-mass distance to the polygon alone, which cannot express
the height at which wind or load acts.

2026-07-11
