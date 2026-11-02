# Cleaning testing

The end-to-end and integration tests for cleaning. Unit tests live beside the
code; the planner tests in
`tests/general/policy/features/cleaning/test_vertical_pass_planner.py` are not
listed here.

## Integration

These run `PaneCleaningWorkflow` against the real runtime controller, the real
stability evaluator, and a fixed-seed scene, in
`tests/general/policy/features/cleaning/test_pane_cleaning_workflow.py`.

### A rectangular pane completes with water only during cleaning

#### Setup

A fixed-seed pane and an allowed cleaning-start pose.

#### Exercise

Advance from `STABILIZING` to `COMPLETED`, one action at a time.

#### Verify

Water is on only in `CLEANING`, every path point is inside the pane, pane
coverage meets the minimum, and the result names the pane and that figure.

### A refused assessment pauses, and a resume reauthorizes water

#### Setup

A started workflow, then a denied, stale, or out-of-envelope assessment.

#### Exercise

Advance once, resume, and advance until the next pass is due.

#### Verify

No mast actuator command reaches the adapter, water is off, the phase is
`PAUSED`, and the water is re-enabled only after the assessment passes.

### Injected faults reach their named safe outcomes

#### Setup

A pass with water on, and the faults injected one at a time.

#### Exercise

Inject contact loss, low water, a force transient, an actuator limit, an abort,
and an e-stop.

#### Verify

Contact loss and low water pause; a force transient and an actuator limit lock
out; an e-stop preempts. Water is off and the fault carries its simulation time.

## E2E

Planned, in `tests/qualification/policy/test_pane_cleaning_pass.py`.

### A pass is measured from mast motion and brush contact

#### Setup

A frozen scene manifest, a qualified robot, and a pane in reach.

#### Exercise

Run the pass on the simulator backend with the brush in contact.

#### Verify

Yaw, elevation, and extension progress over many steps, the brush compresses and
recovers, and the pass ends with water off and the head retracted
([ARM-012](../../../prd.md#mast-and-reach)). Every pose is reached over many
ticks at the declared axis rate, never in one tick, and every credited contact
comes from an engaged tuft, with the engaged band reported beside the
compression.

### The pass completes from several working positions

`tests/qualification/policy/test_pane_cleaning_pass.py::test_the_pass_completes_from_several_working_positions`

#### Setup

One window and at least three feasible working positions: a near, a far, and a
lateral one.

#### Exercise

Plan and run the pass from each working position.

#### Verify

Each run completes the pane inside the same contact and pane coverage bounds,
the plan adapts reach, clearance, and strokes to the position, and no constant
is tuned to one working position
([the working-position cost](../navigation/ADR.md#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score)).

#### Fail

A pass that completes only from the single position the planner was tuned on
fails.

### The carrier bounds the approach and the run names its contact origin

#### Setup

A frozen scene manifest, a qualified robot, and a pane surface declared by the
job specification.

#### Exercise

Run a pass on the simulator backend with the mast loaded.

#### Verify

The press stops on the carrier's clearance, the engaged-set compression stays
inside `0.002` to `0.020 m`, the carrier never comes closer than
`minimum_carrier_clearance_m`, and the result reports `carrier_clearance` and
`declared_job_specification` as its contact and pane surface origins.

#### Fail

A run that presses past the accepted band, that lets the carrier reach the
glass, or that presents an engaged-set reading as the bound that stopped the
press.

### A second pass over one bounded region stays inside the budget

#### Setup

A finished first pass and a model-backed abnormal-soiling request.

#### Exercise

Run one region's extra passes, then request the same region again.

#### Verify

The region is inside the pane, covers at most 25%, is the only active one, and
gets at most two passes; a third request is refused into a review
([CLN-008](../../../prd.md#cleaning)).

#### Fail

A region outside the pane, above the area limit, concurrent with another, or run
a third time fails the test.
