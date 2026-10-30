# 0002: Use Signed Support-Edge Moments For P0 Stability Feasibility

Status: Proposed Date: 2026-07-11 Owner: Maksym Riabov Related requirements:
Software implementation plan, Milestone 4 Related architecture:
[Robot runtime architecture](../software/robot-runtime/architecture.md),
[Hardware architecture](../hardware/architecture.md) Related pull requests:
Pending

## Context

Milestone 4 needs a deterministic, interpretable stability gate before physical
geometry, loads, and calibration exist. The gate must identify whether gravity
and lateral wind overturn the robot around any active support-polygon edge,
while keeping the model independent of Genesis and future hardware firmware.

## Decision Drivers

- Make units, sign, and limiting-edge behavior inspectable in tests and logs.
- Evaluate every support edge rather than relying on one scalar heuristic.
- Preserve a typed parameter revision and uncertainty/freshness boundary.
- Avoid claiming that estimated P0 support geometry is physical validation.

## Considered Options

### Option 1: Signed moments about every convex-hull edge

Project gravity and external wind/load forces into a ground-frame support
polygon. Compute signed torque about each directed edge; the least restoring
edge defines the stability margin.

### Option 2: Centre-of-mass distance only

Compare the gravity-projected centre of mass with a support-polygon distance.
This is simpler but does not directly include wind/load application height or
produce an interpretable overturning moment.

## Decision

Use the robot ground frame: `+X` forward, `+Y` left, `+Z` upward. Support points
are listed counter-clockwise by the evaluator's convex hull. A positive margin
is restoring moment minus the configured minimum margin, in `N·m`; a negative
result fails closed. Wind is an explicit horizontal force at the estimated mast
centre of mass. Slope rotates gravity in the same robot frame.

## Consequences

### Positive

- The limiting edge and signed margin are testable and explainable.
- Wind force, height, mass, slope, and support geometry influence one common
  calculation.
- The feasibility evaluator stays simulator-neutral.

### Negative Or Cost

- The initial mast mass distribution, support contacts, wind load, and tank mass
  remain estimated.
- The model does not replace a CAD-derived linkage, measured support loads, or
  dynamic simulation.

### Follow-Up Work

- Replace estimated support points with drawing-backed leg linkage and measured
  contact geometry.
- Calibrate mass distribution, wind/load, brush, hose, and dynamics from
  restrained physical testing.
- Couple the assessment to policy/mast command authorization when the cleaning
  workflow is introduced.

## Validation And Revisit Trigger

Fixed hand-calculated fixtures and generated monotonic-wind tests validate the
sign convention in P0. Revisit when measured support reactions, a CAD-derived
support layout, or Genesis dynamic validation disagrees with the conservative
static model.
