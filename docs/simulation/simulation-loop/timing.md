# Simulation timing

The simulator backend owns time. This document says how simulation time relates
to the wall clock, which work runs at which rate, what a consumer may assume
about data crossing between rates, which execution profile a run selects, and
what may run inside a step.

## Simulation time

Simulation time advances only when the backend steps. The wall clock never
advances a job: no sleep, no frame rate, and no viewer refresh makes a scenario
do anything. A job attempt is measured in simulation seconds, and every
step-scoped runtime event carries the step index and the simulation timestamp it
was taken at.

The mechanism and safety tick is `0.01 s`, with physics substeps inside it. The
legacy Genesis scene takes three substeps and settles for `1.5 s` after reset
(`src/robot_cleaner/simulation/genesis/environment/residential_physics.py`); the
MuJoCo substep is at most `2 ms`, so its tick takes five
([simulation ADR 09](../ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it)).

Everything that has to expire, settle, or complete is expressed in those units:

- an actuator command timeout is simulated seconds, not a real deadline;
- a reset must settle inside a bounded number of simulated steps;
- a mast deflection fault is confirmed over `0.25` simulated seconds before it
  latches, so bounded deployment overshoot can damp;
- an episode replay compares episode-trace entries by step index and simulation
  time, not by when the run happened.

Two runs of one scene, seed, revision set, and actuator command sequence produce
the same step-scoped values within the recorded tolerances; anything that would
break that is a defect, and the fix is not a wall-clock delay.

## Two rates

There are two rates, and they never borrow each other's authority.

**The mechanism and safety rate is fixed at `100 Hz`.** At every `0.01 s` tick
the loop applies the actuator targets that changed, advances the solver through
its substeps, and collects the minimum coherent measurement that same-tick
control or safety needs. Safety reads measured values at this rate and refuses
with a reason code, so a safety decision is never older than one tick. The
`2 ms` physics substep is a solver-stability bound, not a control rate: deriving
the loop from it would make control run at `500 Hz` for no control or safety
reason
([simulation ADR 09](../ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it)).

**Everything else is slower and event-driven.** Policy proposals, window order,
job records, diagnostics, renders, frame encoding, and storage run between steps
or on their own cadence, and each runtime event they produce names the step it
belongs to. A policy proposal is made when a decision is due, not once per step,
and it is authorized against the measured runtime state snapshot at the step it
is applied to.

**Presentation sits on the slow side, at its own cadence.** The integrated
viewer publishes the visual presentation at `30 Hz` while physics stays at
`100 Hz`: exactly 30 of every 100 mechanism ticks update the presentation, and
keyboard press and release edges reach the control queue independently of that
cadence. Wall-clock pacing exists only to make the viewer usable and changes no
simulated result. Offscreen camera renders follow the same rule and are
scheduled on a fixed subset of ticks rather than every tick. The window itself
is the backend's presentation adapter
(`src/robot_cleaner/simulation/mujoco/viewer.py`); the loop only supplies the
tick and the step's measured values.

## Freshness across rates

A value that crosses from one rate to another carries four things: the step
index, the simulation time, the scene and revision identity it was measured
under, and whether it is valid. Without all four it is not a measurement.

- A value from an earlier step is stale for the consumer, and the consumer
  refuses it with `STALE_SAFETY_INPUTS`, `STALE_ACTUATOR_COMMAND`, or `FRESHNESS_BOUND_EXPIRED`
  rather than using the last good value.
- A cached `SimulationRuntimeStateSnapshot` stays valid only until the next step, reset,
  or direct change to actuator targets. Reusing a cached snapshot never extends
  its freshness and never replaces a measured contact, stability, clearance, or
  fault check.
- A sensor capture older than the step it is joined to becomes `STALE` and loses
  its reference to the captured bytes; a capture from the future is refused
  rather than clamped.
- A missing, occluded, unsupported, or failed channel keeps its own channel
  state. Nothing is filled from a neighbouring view, a review render, or the
  simulator's own truth.
- A cache is invalidated by every step, reset, and actuator command that changes
  its targets.

## Profiles

A run selects its execution profile explicitly; it is never inferred from an
ambient variable.

| Profile | Physics and controller preparation | Simulator-only elastic diagnostic | Used by |
| --- | --- | --- | --- |
| `development` | every tick at `100 Hz` | `10 Hz`, bounding a new diagnostic condition to `0.1` simulated seconds | ordinary development runs and the integrated viewer |
| `production` | every tick at `100 Hz` | every tick | runtime, policy qualification, and elastic-measurement runs |

Reset settlement stays at full rate in both profiles. Neither profile lets
application safety depend on the simulator-only diagnostic: the diagnostic
exists to inspect the mast, and the safety inputs that decide motion are
measured at the mechanism rate. A run that has to measure the mast must select
`production`, or its numbers are a development diagnostic.

The two profile names stay part of the contract when MuJoCo takes over. The
mechanism rate stays at `100 Hz` in both profiles; only the substep count
changes with the backend, and the measured per-tick cost is recorded with each
result.

## Hot-loop rules

A per-step, per-tick, per-frame, and per-scene-object loop is computing code.
The step loop is the primary P0 hot loop, and it stays a thin, bounded path over
mechanism readings; architectural layering does not justify adding work to it.

What a step may do:

- apply actuator targets that changed since the previous step;
- advance the owning clock or solver;
- collect the minimum coherent measurement that same-step control or safety
  needs, reading each tensor once and reusing one sample for both the safety
  check and the policy observation;
- raise a typed fault when a measured value leaves its bound.

What a step must not do:

- plan work, choose a window, order a job, or run a policy proposal;
- walk the scene graph, rebuild geometry, or query the estimated map;
- build a broad policy observation, a new data model, or a formatted log entry;
- render, encode a frame, or write a file or a socket;
- convert between device and host more than the one time per tensor the
  measurement needs;
- resend an actuator target that has not changed.

When a required safety signal is expensive, the loop reads a narrow measured or
estimated input through a bounded reducer, and the richer diagnosis happens
outside the loop with a stated freshness. The safety gate is never deleted,
deferred without a bound, or weakened to make the loop faster.

A new operation proposed for the loop needs its frequency, wall time, transfer
count, and allocation behaviour measured, plus a regression test that counts the
expensive simulator reads or writes, or bounds a representative step time. Scene
build, reset and settle, the stepped job, rendering and encoding, and total wall
time are measured separately, so a slow setup cannot hide a loop regression.
