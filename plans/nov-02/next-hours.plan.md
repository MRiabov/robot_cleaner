# Next-hours plan: one measured static pass

Status (2026-11-02): branch `implement-proper-deterministic-cleaning` at
`2369b873`, with the component mass model landed
([hardware ADR 18](../../docs/hardware/ADR.md#18-one-component-list-carries-the-machines-mass)).
The machine's mass and the stroke curve are the packaging study's, through one
component list, so the config, the URDF, the gate, and the envelope describe
one machine. No rung-0 result; the run aborts at the first waypoint.

The independent measurement is deferred by the owner. Evaluation is per
capability and custom to each policy evaluation, never a shared framework, so
nothing in this batch waits on the stacked `capability-evaluation` branch.

Context and decisions:

- [The cleaning pass plan](../nov-01/cleaning-pass.plan.md) — the ladder, the
  five stroke predicates, the reward window, and the 5-minute simulation budget.
- [The spec-to-code checklist](../nov-01/spec-to-code-checklist.md) — what is
  code and what is still specification.
- [Cleaning ADR 03](../../docs/policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre)
  and [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression)
  — credit on the carrier pose and the gap, never on the engaged tips.
- [Manual verification](../../docs/policy/features/cleaning/manual-verification.md)
  — the plan view and the workable-window completion case.

## Goal

One face reaches a recorded rung 0. Rungs 1 to 3 follow; the static pass is the
branch's last acceptance, after the documented decisions land.

The batch is judged by the recorded run and the owner's review, not by a
screenshot: the record names every waypoint's carrier pose, gap, and contact
state, and the plan view draws it over the window. The pass may take up to 5
minutes of simulation time; there is no wall-time target.

The independent measurement is deferred. When the cleaning capability is
evaluated, that evaluator is built for this capability alongside it — not as a
shared evaluation framework, and not before the pass works. Until then the five
predicates are read from the record by the owner, and the policy's claim is not
treated as the measurement.

## Requirements that hold across the batch

1. The policy reads the estimated map. At P0 the estimated map is the compiled
   scene passed through the estimator adapter; at P1 the estimator replaces the
   adapter.
2. A stroke is credited on the carrier gap and the engaged width `2√(2Rδ)`. The
   engaged tip locates contact; it does not credit.
3. The five predicates are carried, continuous, on plan, seated, and complete.
   The next five uncredited strokes are the reward window; a zero outside it is
   not a failure.
4. No settle time, waypoint spacing, correction step, or tick budget is traded
   for wall time.
5. A run is repeatable from the seed, the profile, the window, and the
   stand-off.
6. The P0 and P1 machine is the packaging study's `21.8 kg` chassis plus its
   `10 kg` tank. The `10 kg` chassis is a P2/P3 target and does not govern a
   run.

## The static pass is the last acceptance

The branch's documented decisions land before the static pass is accepted. A
static pass accepted first would be invalidated by the next decision that lands,
so rung 4 is the end of the branch, not the first milestone.

Rungs 0 to 3 are development runs. They may run before every decision lands;
they are not acceptance.

The decisions that land before rung 4:

- the carrier-clearance press and the per-stroke credit;
- faces and named regions, and the frame as part of pane completion;
- the per-edge `g` stability gate;
- the outrigger lock;
- the elevation lower stop at `0.18 rad`;
- the `0.005 m` design compression and the held-compression swath;
- the 90 degree tuft bed and the `ROB-006` tuft budget;
- the plan view.

Water and rinse are not modelled at P0; they are P2 and are not on this list.
The independent measurement is deferred and is not on it either.

## Decisions recorded on 2026-11-02

| Question | Answer |
| --- | --- |
| Per-edge gate now, or `N·m` until later | Per-edge `0.10 g` before the static pass; `0.15 m` was the old clearance proxy, not a separate distance |
| Outrigger lock or oracle | The lock; a deployed leg is locked, so there is no oracle |
| Frame in P0 completion | Yes; glass alone is incomplete |
| Water and rinse in P0 | Not modelled; the P0 pass is dry |
| Swath compression | `0.005 m` design; credit the compression the pass holds |
| Claim tolerance | Deferred with the measurement; not a blocker |
| `ROB-006` | A tuft bed on a `90` degree convex bed, with a tuft budget |
| Elevation lower stop | Before the static pass |

## PR 1 — Freeze the credited stroke (docs)

Goal: the five predicates and the per-sample contact state are canonical, with
`Carried` on the carrier gap and the engaged width.

In scope: the cleaning requirements and data models; the plan's stale predicate
text; the manual-verification wording.

Out of scope: code.

Acceptance: the docs checks pass, the five predicates appear in the cleaning
requirements, and no document credits coverage from the engaged-tip centroid.

## PR 1b — The P0 mass and the stroke curve (done)

Landed as `73525e3b` with
[hardware ADR 18](../../docs/hardware/ADR.md#18-one-component-list-carries-the-machines-mass).
`config/hardware/mass-components.json` is the one list; the build places it,
`p0-feasibility-v1` reads it, the URDF's `10 kg` chassis is zero, and the
derivations assert the built mass instead of overwriting the chassis.

The curve follows the derived column, not the research table: `3.92 m` at
`30°`, full from `55°`. The table's `4.23 m` carries the study's tank centre and
a trim the study draws with the legs stowed, which is why it is kept as the
comparison column rather than copied into the code.

Acceptance met: the config, the mechanism, the gate, and the envelope carry one
mass and one centre of mass; the three derivation caches are refreshed; the
stability, reach-envelope, mechanism, and policy tests pass.

## PR 2 — The independent measurement (deferred)

Deferred by the owner on 2026-11-02. Evaluation is per capability: the cleaning
evaluator is built with the cleaning capability when it is built, and it is not
a shared framework.

What the deferral does not change: the credit rule (PR 1), the per-waypoint
record (PR 3), and the plan view (PR 6). What it changes: a rung is accepted on
the record and the owner's review, not on an independent score.

## PR 3 — The raw sample record (code)

Goal: a run writes what a person needs to check it — the carrier pose, gap,
stroke id, waypoint index, and contact state at every waypoint — and the result
carries the per-stroke verdicts.

In scope: the per-waypoint record, the `WindowCleaningResult` fields, and the
trace or observation reference the record joins.

Out of scope: the full pass.

Acceptance: a one-waypoint integration test writes the record and reads it back;
the record is the run's own measurement, not a restatement of the plan the
executor was given.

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

Goal: the rung 0 run is recorded and read against the plan.

In scope: the recorded run, the reward sequence, and the record.

Out of scope: rungs 1 to 4.

Acceptance: a recorded artifact under `artifacts/` and the five predicates read
per stroke from the record, by the owner. A deliberately shifted run shows up as
an off-plan stroke in the record and in the plan view.

## PR 6 — The plan view (code, parallel)

Goal: the 3D scene draws the plan over the window with the next five uncredited
strokes brighter, and `clean_window.py` draws the same plan in its viewer mode.

In scope: the shared view function, the plan drawing, and the
manual-verification entry point.

Out of scope: changing the plan or the pass.

Acceptance: the scene opens, the left button orbits and the right button pans,
the plan is visible over the window, and the manual case can be run.

## PR 7 — Rungs 1 to 3 (runs)

Goal: 2, 4, and 10 strokes, each recorded and read.

In scope: the three recorded runs, the reward sequence, and the record.

Out of scope: the static pass, faces, multi-window execution, and water.

Acceptance: each rung's record and the owner's review of it. Rung 3 is ten
strokes; the static pass is a later acceptance, after the documented decisions.

## Order and handoff

1. PR 1 lands first; the owner reviews the five predicates before code.
2. PR 1b follows PR 1 and lands before any rung. The mass and the curve change
   the working position and the reachable floor and head; a rung run before it
   measures the wrong machine.
3. PR 4 and PR 6 run in parallel; PR 6 changes no pass behaviour.
4. PR 3 follows PR 4; it is the join between the run and the record.
5. PR 5 follows PR 3; rung 0 is the first result.
6. PR 7 follows PR 5, one run per rung, each recorded and read before the next
   starts.
7. The static pass follows the documented decisions, not this batch. It is the
   last acceptance, after faces, the frame, the per-edge gate, the outrigger,
   the elevation stop, the compression, and the brush design.

PR 2 is deferred and is not on this order.

Do not start a rung until its record and the plan view can show the accepted and
refused waypoints.

## Decisions needed before the batch

- The stop condition `N`: after `N` rung-0 attempts, stop and attribute to the
  mechanism or the approach. Proposed `N = 5`.
- The viewer before rung 0, or after it: proposed parallel, because it changes no
  pass behaviour.

The governing curve is decided: the research table and the packaging study's
mass. PR 1b carries the correction.

## What not to do

- No multi-face windows in this batch; they land before the static pass. No
  multi-window execution, navigation, water, or P1 splits.
- No static pass acceptance before the documented decisions land.
- No `10 kg` chassis and no mixing the research curve with the shipped config.
- No evaluator in this batch; the independent measurement is deferred.
- No new shared evaluation framework, ever.
- No wall-time target and no raising a rung to make a lower one pass.
