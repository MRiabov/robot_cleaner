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

Superseded 2026-11-02 by
[03](#03-the-gate-reports-a-tipping-acceleration-per-support-edge): the moment
stays the calculation, but the gate reports it as an acceleration in `g` per
edge.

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

### 03. The gate reports a tipping acceleration per support edge

**Decided:** each support edge reports the horizontal acceleration the pose can
absorb before the projected centre of mass crosses it, `a = g·d/h`, where `d`
is the signed distance from the projection to the edge and `h` is the
centre-of-mass height. The wind moment at its application height is subtracted
from the restoring moment first, so `a` is what remains after the disturbance.
A pose is permitted when every edge's `a` is at least
`minimum_tipping_acceleration_g`, `0.10 g` in `p0-feasibility-v1`, and the
assessment carries each edge's available acceleration, its requirement, and its
signed margin in `g`. The limiting edge is the one with the smallest margin.

**Why:** a length in metres is not comparable with a force, and one length
cannot describe three directions. Expressing the same restoring moment as an
acceleration in `g` lets the wind and the stroke requirement be read in one
unit, and the front edge's `0.10 g` reproduces the stroke curve's `0.15 m`
clearance at full stroke
([hardware ADR 13](../../../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).

**Rejected:** the `20 N·m` minimum, which mixed the machine's mass and the
requirement into one number and hid the edge height that makes the same
clearance a different acceleration across the workspace.

2026-11-02

## Open questions

- Does the static assessment carry the brush reaction as a force at the pane, or
  is base drift under contact a separate requirement? The pass presses at the
  working elevation and the gate has no dynamic term; the answer changes
  [03](#03-the-gate-reports-a-tipping-acceleration-per-support-edge) and the
  stability requirement.
