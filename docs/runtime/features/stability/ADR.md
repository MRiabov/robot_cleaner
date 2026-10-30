# Stability decisions

Numbered decisions owned by the stability feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. Stability is a signed moment about every support edge

**Decided:** the stability margin is the smallest signed moment about any edge
of the support polygon, minus the configured minimum, in N·m. The robot ground
frame is +X forward, +Y left, +Z up, and the support points are ordered
counter-clockwise around their convex hull. Wind is a horizontal force at the
estimated mast centre of mass; slope rotates gravity in the same frame. A
negative margin rejects the actuator command.

**Why:** every edge is evaluated, the limiting edge and its sign are testable,
and wind height, mass, slope, and support geometry enter one calculation that
does not depend on the simulator.

**Rejected:** centre-of-mass distance to the polygon alone, which cannot express
the height at which wind or load acts.

2026-07-11

### 02. Every assessment carries the revision of its parameters

**Decided:** the feasibility assumptions are a versioned, checked-in parameter
set, and every `StabilityAssessment` carries its `parameter_revision` beside the
decision and the margin. A caller names the mast mass case it used, and the P0
support points are scenario geometry rather than measured support geometry.

**Why:** a margin means nothing without the mass, the support polygon, and the
minimum it was measured against. Carrying the revision makes a stored assessment
comparable with the assumption that produced it, and it keeps a scenario
estimate from being read as a physical-stability claim.

**Rejected:** defaults compiled into the evaluator, which changed the numbers a
stored result referred to without changing the result.

2026-07-11
