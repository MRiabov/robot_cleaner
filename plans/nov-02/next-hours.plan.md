# Next-hours plan: one measured static pass

Status (2026-11-02): branch `implement-proper-deterministic-cleaning` at
`94bea0f0`, docs-only; the evaluation decision is on the stacked
`capability-evaluation` branch at `aff47972`. The owner chose the packaging
study's `21.8 kg` chassis plus its `10 kg` tank as the P0 and P1 machine; the
shipped config and the stroke curve are still the `10 kg` drift. No rung-0
result. The run aborts at the first waypoint, and the measurement is
specification only.

Context and decisions:

- [The cleaning pass plan](../nov-01/cleaning-pass.plan.md) — the ladder, the
  five stroke predicates, the reward window, and the 5-minute simulation budget.
- [The spec-to-code checklist](../nov-01/spec-to-code-checklist.md) — what is
  code and what is still specification.
- [Cleaning ADR 03](../../docs/policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)
  and [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  — credit on the carrier pose and the gap, never on the engaged tips.
- [Evaluation ADR 02](../../docs/evaluation/ADR.md#02-one-predicate-two-adapters-oracle-truth-and-the-estimated-map)
  — one predicate, two adapters; at P0 the estimated map is the compiled scene
  through the estimator adapter.
- [Manual verification](../../docs/policy/features/cleaning/manual-verification.md)
  — the plan view and the workable-window completion case.

## Goal

One window the job does not skip completes a static pass, scored by a measurement
that fails on known-bad data. Rung 0 is the first gate; the batch stops at the
first rung that fails.

The batch is judged by the measurement, not by a screenshot. The pass may take up
to 5 minutes of simulation time; there is no wall-time target.

## Requirements that hold across the batch

1. The measurement is per capability, not a shared framework. It reads the
   compiled scene and the recorded carrier pose, and it never reads the policy's
   claim.
2. The policy reads the estimated map. At P0 the estimated map is the compiled
   scene passed through the estimator adapter; at P1 the estimator replaces the
   adapter.
3. A stroke is credited on the carrier gap and the engaged width `2√(2Rδ)`. The
   engaged tip locates contact; it does not credit.
4. The five predicates are carried, continuous, on plan, seated, and complete.
   The next five uncredited strokes are the reward window; a zero outside it is
   not a failure.
5. A claim and a measurement that disagree beyond the recorded tolerance make
   the attempt unmeasured, attributed to its earliest owner.
6. No settle time, waypoint spacing, correction step, or tick budget is traded
   for wall time.
7. A run is repeatable from the seed, the profile, the window, and the
   stand-off.
8. The P0 and P1 machine is the packaging study's `21.8 kg` chassis plus its
   `10 kg` tank. The `10 kg` chassis is a P2/P3 target and does not govern a
   run.

## PR 1 — Freeze the credited stroke (docs)

Goal: the five predicates and the per-sample contact state are canonical, with
`Carried` on the carrier gap and the engaged width.

In scope: the cleaning requirements and data models; the plan's stale predicate
text; the manual-verification wording.

Out of scope: code.

Acceptance: the docs checks pass, the five predicates appear in the cleaning
requirements, and no document credits coverage from the engaged-tip centroid.

## PR 1b — Correct the P0 mass and the stroke curve (code and config)

Goal: the config, the URDF, and the stroke curve carry the packaging study's
mass and centre of mass; the curve matches the research table.

This is not a table edit. The mass and the curve are read by the stability gate,
the reach envelope, the working-position search, the executor, and the
stability review. Change them in one PR, not piecemeal.

Consumers to audit:

- `config/stability/p0-feasibility-v1.json` — `chassis_mass_kg` and
  `chassis_com_m`; keep `tank_capacity_kg`.
- `P0_MAST_STROKE_ENVELOPE` in
  `simulation/hardware_definition/reach_envelope.py` — regenerate to the
  research table: `4.23 m` at `30°`, `4.41` at `35°`, `4.65` at `40°`, `4.95`
  at `45°`, `5.00` from `50°`.
- `tests/general/simulation/hardware_definition/test_reach_envelope.py` — the
  `3.59` and `3.77`/`3.96` assertions and the "sixty degrees" name.
- `tests/general/runtime/features/stability/test_stability_policy.py` and
  `test_stability_review_artifacts.py` — the shipped config's mass and margin.
- `src/robot_cleaner/policy/features/cleaning/single_pane.py`,
  `.../window/cleaning.py`, and
  `.../navigation/planning/working_position.py` — the executor's envelope and
  the reachable floor and head.
- `scripts/robot/render_stability_review.py` — the review's mass.
- `docs/runtime/features/stability/{README,data-models,file-trees}.md` — the
  config's mass.
- `docs/hardware/{stability,todo}.md`, `docs/development-context.md`, and
  `docs/hardware/research/mast-reach-limits/README.md` — the mass basis.
- the URDF's `22.56 kg` total — reconcile with the study's `21.8 kg` and the
  config's centre of mass.

Acceptance: the config, the URDF, and the study carry one mass and one centre of
mass; the envelope matches the research table; the stability-review artifacts
are regenerated; the working position and the reachable floor and head for a
known window are recorded; the hardware, stability, navigation, and cleaning
tests pass.

## PR 2 — The measurement function (code, no simulator)

Goal: `evaluate_stroke(plan, samples)` returns the five predicates and
`evaluate_pass` returns the coverage; a known-good fixture passes and each
known-bad fixture fails the intended predicate.

In scope: the typed sample, the per-sample contact state, the stroke verdict, the
pass measurement, fixtures, and unit tests.

Out of scope: the simulator, the policy, and the viewer.

Acceptance: a focused pytest run over the measurement tests, importing no
simulator. A dropped waypoint, an out-of-band gap, an off-plan stroke, an
unseated waypoint, and a cross-stroke join each fail their predicate.

## PR 3 — The raw sample record (code)

Goal: a run writes the samples the measurement reads, and the result carries the
per-stroke verdicts.

In scope: the per-waypoint record — carrier pose, gap, stroke id, waypoint
index, contact state — the `WindowCleaningResult` fields, and the trace or
observation reference the record joins.

Out of scope: the full pass.

Acceptance: a one-waypoint integration test writes the record, reads it back, and
the measurement consumes it without the policy's claim.

## PR 4 — Survivable execution (code)

Goal: one stroke reaches its last waypoint without raising; a refused waypoint
is recorded and the stroke continues; each solve seeds from the previous waypoint
and clamps to the joint band.

In scope: `_servo_to`, `_reach_waypoint`, `_execute_pose`, `_require_mast`, and
the envelope check.

Out of scope: the full pass, the viewer, and water.

Acceptance: `clean_window.py --max-strokes 1` exits 0, writes a result with
`executed_strokes=1`, and the record names the accepted and refused waypoints.

## PR 5 — Rung 0, measured (run)

Goal: the rung 0 run is scored by PR 2's function, and the claim and the
measurement agree within the recorded tolerance.

In scope: the recorded run, the reward sequence, and the measurement output.

Out of scope: rungs 1 to 4.

Acceptance: a recorded artifact under `artifacts/` and one measurement file that
names the five predicates per stroke. A deliberately shifted run fails the
measurement.

## PR 6 — The plan view (code, parallel)

Goal: the 3D scene draws the plan over the window with the next five uncredited
strokes brighter, and `clean_window.py` draws the same plan in its viewer mode.

In scope: the shared view function, the plan drawing, and the
manual-verification entry point.

Out of scope: changing the plan or the pass.

Acceptance: the scene opens, the left button orbits and the right button pans,
the plan is visible over the window, and the manual case can be run.

## PR 7 — Rungs 1 to 4 (runs)

Goal: 2, 4, 10, and the whole static pass, each scored by PR 2, then the
workable-window completion case on at least three windows.

In scope: the four recorded runs, the reward sequence, the measurement per rung,
and the manual case.

Out of scope: faces, multi-window execution, and water.

Acceptance: each rung's record and measurement; rung 4 completes a window the
job does not skip at or above the `0.80` pane coverage minimum.

## Order and handoff

1. PR 1 lands first; the owner reviews the five predicates before code.
2. PR 1b follows PR 1 and lands before any rung. The mass and the curve change
   the working position and the reachable floor and head; a rung run before it
   measures the wrong machine.
3. PR 2 and PR 4 run in parallel. PR 6 runs beside them, because it changes no
   pass behaviour.
4. PR 3 follows PR 2 and PR 4; it is the join between the record and the
   measurement.
5. PR 5 follows PR 3; rung 0 is the first result.
6. PR 7 follows PR 5, one run per rung, each measured before the next starts.

Do not start a rung until the measurement can fail on a known-bad record.

## Decisions needed before the batch

- The stop condition `N`: after `N` rung-0 attempts, stop and attribute to the
  mechanism or the approach. Proposed `N = 5`.
- The viewer before rung 0, or after it: proposed parallel, because it changes no
  pass behaviour.

The governing curve is decided: the research table and the packaging study's
mass. PR 1b carries the correction.

## What not to do

- No multi-face windows, multi-window execution, navigation, water, or P1
  splits.
- No `10 kg` chassis and no mixing the research curve with the shipped config.
- No new shared evaluation framework.
- No wall-time target and no raising a rung to make a lower one pass.
