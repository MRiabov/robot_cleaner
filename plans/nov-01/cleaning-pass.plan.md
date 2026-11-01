# Deterministic cleaning pass plan

Status (2026-11-01): in flight on `implement-proper-deterministic-cleaning`. The
branch does not succeed at zero strokes and it does not succeed at 38. It
produces strokes that are credited for the wrong reason: scattered incidental
contact on glass, joined wherever two samples happen to be close, counted as if
the planned stroke had run.

```
Working position: stand-off +0.40 m, reachable floor 0.141 m, reachable glass 0.901
Planned 38 strokes, planned pane coverage 0.901
RuntimeError: ACTUATOR_COMMAND_EXCEEDS_MECHANISM
```

## Context and decisions

- Step 8 is closed by a recorded pass, not by a plan and not by a test.
  [The build order](../../docs/development-plan.md#the-build-order) and
  [cleaning manual verification](../../docs/policy/features/cleaning/manual-verification.md)
  both say so, and no case there has ever been accepted.
- The July failure is still the shape of the problem: the attempt reached
  contact without sweeping the pane, and reported a contact fault instead of a
  result ([abandoned pull request triage](../oct-29/abandoned-pr-triage-2026-07.md)).
- **Decision: a stroke succeeds only in sequence.** The pass advances stroke by
  stroke and waypoint by waypoint. The next move is a function of the last one,
  not of wherever contact happened to occur.
- **Decision: a narrow shuffle is allowed; a skip is not.** Within one stroke the
  executor may retry a waypoint or step to the adjacent one a bounded number of
  times, deterministically, and records each such move. It may never accept a
  later waypoint before an earlier one, reorder strokes, or credit a stroke it
  did not traverse.
- **Decision: stop optimizing the whole window at once.** Succeed at two strokes
  before four, at four before ten, at ten before the window. A two-stroke run
  either sweeps in order or it does not.

## What counts as a succeeded stroke

All five hold, or the stroke did not succeed and its coverage is not credited.

1. **Ordered.** Waypoint `k` is accepted only after waypoint `k-1`, from the
   stroke's start to its end. Progress is monotone.
2. **Carried.** Every accepted waypoint reports an engaged tip and a compression
   inside `0.005` to `0.015 m`.
3. **Continuous.** A swept segment exists only between two consecutive accepted
   waypoints of the same stroke. Never across a stroke boundary, never across a
   gap larger than one waypoint spacing.
4. **On plan.** Credit belongs to the planned stroke's region. Contact on glass
   elsewhere in the pane is not coverage of this stroke.
5. **Complete.** The stroke's last waypoint is reached. A partial stroke is a
   partial result, reported as such.

## Why the current metric cannot say that

`swept_pane_coverage_ratio` takes one flat tuple of contact points. It has no
stroke identity, no order, and no notion of the plan:

- It joins any two **consecutive list entries** within `0.30 m`, including the
  last accepted point of one stroke and the first of the next, crediting a
  segment the head never swept.
- It also stamps every point as a zero-length segment, so an **isolated**
  contact credits a full brush footprint. Scattered contact therefore
  accumulates coverage without any stroke being executed.
- It measures coverage of the **pane**, not of the plan. A path that touches
  glass in the wrong order, at the wrong place, still scores. Touching every
  part of the pane by accident scores `1.0`.

That is the whole failure mode in one sentence: the metric answers "did the
brush touch this glass at some point", and the question is "did the pass run".

## The ladder

The rung is the number of strokes planned for the run, cut with the existing
`--max-strokes` flag. Each rung has its own gate, and no rung is raised until
its gate passes.

| Rung | Strokes | What it proves | Gate |
| --- | --- | --- | --- |
| 0 | 1 | The head reaches the planned start, presses to the design compression, and runs one stroke end to end in order | Every waypoint accepted in order; compression inside `0.005` to `0.015 m` on every sample; no refused pose; the stroke retracts and stops |
| 1 | 2 | The same, twice in a row, with the band change between them | Both strokes pass the rung-0 gate; the second does not degrade the first; no join across the stroke boundary |
| 2 | 4 | Two band changes and both stroke directions | All four pass the rung-0 gate; per-stroke contact is level, not falling |
| 3 | 10 | The top-frame pass plus the first body band | All ten pass the rung-0 gate; the frame strokes do not spend the body strokes' contact |
| 4 | 38 | The whole window | Whole-pane coverage at or above the `0.80` minimum, every credited sample on its planned stroke |

A rung gate is per stroke and includes order. Whole-pane coverage is the gate
only at rung 4, because two strokes cannot reach `0.80` and a ratio that is low
by construction is not a measurement.

`clean_window.py` exits `1` whenever coverage is below the minimum, so rungs 0
to 3 exit `1` by definition. Read the stroke measurements, not the exit code.

## What blocks rung 0

Three things, all small, and none is the planner's geometry.

1. **No per-stroke result.** `WindowCleaningResult` aggregates every stroke into
   one compression pair and one contact count, and `contact_points` is a flat
   tuple. Rung 0 needs, per stroke: the waypoints attempted in order, which were
   accepted, the contact count, the compression range, the first refused
   waypoint, and every shuffle move. This is the first change, because every
   gate above is per stroke.
2. **The credit is not attached to the plan.** Coverage must be computed per
   stroke against that stroke's planned region, with joins only inside a stroke
   and no isolated-point stamp. That is the change that makes a random run score
   like a random run. It belongs in `planning.py` beside the existing metric,
   with the July observations kept: consecutive samples are still joined, because
   point stamping under-counts a correct sweep.
3. **A refused pose kills the run.** `_execute_pose` gates on
   `MastStrokeEnvelope.permits`, which checks the elevation band and the stroke
   and does not check yaw or the extension lower bound. `_servo_to` adds
   `_joint_increment` steps without clamping back to the joint band, so the
   servo can walk a joint outside it; the only check left is the runtime, which
   refuses the actuator command and raises. A pose the machine cannot hold is a
   property of the plan, not an exception: record the waypoint as unreachable
   and keep the rest of the stroke.

## Rules

- **A contact failure is not a planning failure.** Do not touch the planner's
  stroke geometry while a rung's strokes fail to sweep. A geometry change at a
  contact failure re-plans around the bug and hides it.
- **Do not raise the rung to make a rung pass.** A two-stroke run that sweeps one
  stroke is a one-stroke result, and it is recorded as one.
- **A shuffle is evidence, not success.** A rung that passes only because the
  executor shuffled around a bad waypoint is recorded as passing with shuffles,
  and the shuffle count is the next thing to remove.
- **Keep every run.** The rung, the seed, the stand-off, the plan, the result,
  and the recording go in `artifacts/`, and the numbers go into a row here
  before the next rung starts.
- **The reach envelope stays.** It is the gate July proved was missing, and it
  is correct to refuse a window the machine cannot hold. A refusal at rung 4
  with the numbers that say why is a result; a crash is not.

## Order and handoff

Items 1 to 3 below are specification changes before they are code changes. The
per-stroke result, the ordered credit, and the refused pose belong in
[cleaning data models](../../docs/policy/features/cleaning/data-models.md),
[requirements](../../docs/policy/features/cleaning/requirements.md), and
[testing](../../docs/policy/features/cleaning/testing.md), reviewed before the
code moves.

1. Per-stroke identity, order, and shuffle recording in the result.
2. Per-stroke coverage credit against the planned stroke, replacing the flat
   tuple.
3. The survivable refusal.
4. Run rung 0 and record it. If one stroke sweeps in order, rung 1 is next and
   nothing else changes. If it does not, the failure is in `_reach_waypoint` or
   the engaged-tip measurement, and it is fixed there.
5. Rungs 1 to 3 in order, one run each.
6. Rung 4, the recording, and the `manual-verification.md` row.

The rung that first fails is the branch's scope boundary. Everything past it
(the runoff strip, the second-pass box, the fake safety gate yaw in
[the cleaning todo](../../docs/policy/features/cleaning/todo.md)) waits for a
window that sweeps.
