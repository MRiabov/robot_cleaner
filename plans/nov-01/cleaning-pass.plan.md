# Deterministic cleaning pass plan

Status (2026-11-01): in flight on `implement-proper-deterministic-cleaning`, at
**zero strokes**. The plan is good and the execution is not: the last run
aborts on its first waypoint, and the last recorded measurement is from a build
older than the reach envelope.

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
- **Decision: stop optimizing the whole window at once.** The whole-window
  number mixes four independent failures — reach, press, contact, tracking — and
  a single ratio cannot say which one broke. A two-stroke run either sweeps or
  it does not.
- **Decision: the unit is one stroke.** Succeed at two before four, at four
  before ten, at ten before the window. Each rung is a separate run with its own
  numbers, kept.
- The baseline is zero. Not "0.219 coverage of 38 strokes": that run was
  executed by a build the current one replaced, and a stroke that is commanded
  and not swept is not a stroke this plan counts as succeeded. Every number
  below is measured on the current build.

## The ladder

The rung is the number of strokes planned for the run, cut with the existing
`--max-strokes` flag. Each rung has its own gate, and no rung is raised until
its gate passes.

| Rung | Strokes | What it proves | Gate |
| --- | --- | --- | --- |
| 0 | 1 | The head reaches the planned start, presses to the design compression, and holds one stroke end to end | Every waypoint on the stroke reports an engaged tip; compression inside `0.005` to `0.015 m` on every sample; no refused pose; the stroke retracts and stops |
| 1 | 2 | The same, twice in a row, with the band change between them | Both strokes pass the rung-0 gate; the second does not degrade the first |
| 2 | 4 | Two band changes and both stroke directions | All four pass the rung-0 gate; per-stroke contact is level, not falling |
| 3 | 10 | The top-frame pass plus the first body band | All ten pass the rung-0 gate; the frame strokes do not spend the body strokes' contact |
| 4 | 38 | The whole window | Pane coverage at or above the `0.80` minimum, measured from engaged tips |

A rung gate is per stroke. Whole-pane coverage is the gate only at rung 4,
because two strokes cannot reach `0.80` and a ratio that is low by construction
is not a measurement.

`clean_window.py` exits `1` whenever coverage is below the minimum, so rungs 0
to 3 exit `1` by definition. Read the stroke measurements, not the exit code.

## What blocks rung 0

Two things, both small, and neither is the planner.

1. **No per-stroke result.** `WindowCleaningResult` aggregates every stroke into
   one compression pair and one contact count. A two-stroke run cannot be read:
   it cannot say which stroke swept and which did not. Rung 0 needs, per stroke,
   the waypoint count, the contact sample count, the compression range, and the
   first refused waypoint. This is the first change, because every gate above is
   per stroke.
2. **A refused pose kills the run.** `_execute_pose` gates on
   `MastStrokeEnvelope.permits`, which checks the elevation band and the stroke
   and does not check yaw or the extension lower bound. `_servo_to` adds
   `_joint_increment` steps without clamping back to the joint band, so the
   servo can walk a joint outside it; the only check left is the runtime, which
   refuses the actuator command and raises. A pose the machine cannot hold is a
   property of the plan, not an exception: record the waypoint as unreachable
   and keep the rest of the stroke.

## Rules

- **A contact failure is not a planning failure.** Do not touch the planner
  while a rung's strokes fail to sweep. A planner change at a contact failure
  re-plans around the bug and hides it.
- **Do not raise the rung to make a rung pass.** A two-stroke run that sweeps one
  stroke is a one-stroke result, and it is recorded as one.
- **Keep every run.** The rung, the seed, the stand-off, the plan, the result,
  and the recording go in `artifacts/`, and the numbers go into a row here
  before the next rung starts.
- **The reach envelope stays.** It is the gate July proved was missing, and it
  is correct to refuse a window the machine cannot hold. A refusal at rung 4
  with the numbers that say why is a result; a crash is not.

## Order and handoff

1. Rung-0 instrumentation and the survivable refusal. Tests in
   `tests/general/policy/features/cleaning/`; no scene or planner change.
2. Run rung 0 and record it. If one stroke sweeps, rung 1 is next and nothing
   else changes. If it does not, the failure is in `_reach_waypoint` or the
   engaged-tip measurement, and it is fixed there.
3. Rungs 1 to 3 in order, one run each.
4. Rung 4, the recording, and the `manual-verification.md` row.

The rung that first fails is the branch's scope boundary. Everything past it
(the runoff strip, the second-pass box, the fake safety gate yaw in
[the cleaning todo](../../docs/policy/features/cleaning/todo.md)) waits for a
window that sweeps.
