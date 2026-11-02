# Manual verification

What a person has to see before a behaviour is accepted, and what an automated
pass does not prove. The automated checks are in
[docs and code quality checks](docs-and-code-quality-checks.md), the tiers in
[testing](../testing.md), and the CI jobs in [CI and CD](../ci-cd.md).

## Visual acceptance

A claim about what the robot does is accepted only when the owner has seen it
and either accepted it or named a correction. A green test is not that
acceptance. A test can show that a joint moved; it cannot show that the job was
done, and the owner is the only reader who can say the behaviour is right.

What is kept is a reproducible scenario, not a session someone happened to run:

- a script in `scripts/manual-verification/<epic>/.../<feature>/` sets the
  case, its parameters, and its seed, then drives or scripts the behaviour and
  writes the output;
- the output is written to that script's `artifacts/<name>/` directory, beside
  it and outside Git: a recording or a frame set plus a one-screen summary of
  the cases, their parameters, and the observable each case expects;
- the cases cover the nominal behaviour and the edges that are hard to provoke
  by hand, because the scenario sets them instead of waiting for them: wind at
  the envelope, a slope at the limit, an obstruction at the clearance, a refusal
  at each reason code;
- the owner's verdict is kept with the output: accepted, or a correction that
  names the case.

The case table is the feature's `manual-verification.md`, and its `Status`
column is the owner's acceptance: `Not run`, `Accepted`, or `Correction`,
written by the owner and by no one else. The run writes the same table with its
parameters and results beside the output, so a case cannot exist only in a
recording.

A feature's script pre-proves that feature in isolation. The composed behaviour
— drive, then clean, then leave — is judged on the whole job, and the
composition is fixed when a real failure shows what it needs rather than planned
case by case in advance.

Driving exists today as
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`,
which runs the MuJoCo robot through the runtime with `--viewer` and
`--scripted --video`, and `render_stability_review.py` for a pose set. They are
the precedent for the entry points: interactive control, a captured recording,
and an owner review.

## The live review instrument

`scripts/manual-verification/review_scene.py` is the generic entry point. It
generates a residential scene, spawns the robot at a random position in it, and
opens the interactive window. A random draw is accepted only after the built
machine has settled upright and near the draw; a draw that ends on its side,
slides away, or raises a fault is redrawn, and the qualified spawn is the last
resort. A spawn height is an absolute height in the world frame, so a
raised-basement terrace whose street sits below the scene origin is a valid
spawn. A person drives with the manual vocabulary, and the window carries a
measurement readout of what the machine currently reports: the measured chassis
tilt and whether the safety gate accepts it, both support loads, both outrigger
extensions and whether the deployed lock is engaged, the chassis rise since the
spawn, the mast pose, and the brush compression. `R` writes that readout to the
session log, and every session writes a summary and a JSONL event log beside the
entry point.

The review keys are deliberately a superset of driving:

| Key | Effect |
| --- | --- |
| `R` | Report every measured value; append it to the session log |
| `T`, `F` | Shove the chassis about the roll or pitch axis, so the IMU sees a real attitude change |
| `N` | Select the next window by distance from the chassis |
| `P` | Plan the selected window at its working position and draw the plan in the scene |
| `Y` | Place the chassis at the selected window's working position, without cleaning |
| `G` | Place the chassis there, deploy the supports, and run the window's whole pass |

The shove is a physical input to the simulation, not a written sensor value: the
machine moves, the IMU measures the motion, and the gate reports what it makes
of it. A tilt beyond `0.12 rad` refuses mast operation with `UNSAFE_TILT`; a
tilt sample older than `0.1 s` refuses it with `STALE_TILT`; and within the
bound the stability margin falls as the measured tilt grows. The qualified front
spawn on seed `801` stands on the frontage grade at `0.156 rad` of pitch, so the
readout reports `UNSAFE_TILT` there before anything is moved; driving to the
approach pose or onto level ground brings it back inside the bound. That is the
case the readout is for: tilt, mount rise, deployed-leg lock, and elevation
limits are all read from the same session instead of from a special script per
case.

A placement rebuilds the machine at the new pose rather than resetting it in
place, because the chassis anchor is a weld whose rest pose is fixed when the
mechanism is compiled. The review window and the recorder are rebound to the
rebuilt machine. If the planned working position puts the pads on ground higher
than the wheel plane, the deployment stalls below the `0.24 m` interlock; the
instrument prints that refusal and retries closer to the approach, because a
support that cannot carry the mast is not a working position. A stand-off the
reviewer named is never overridden.

`--preset plan` and `--preset clean` are the special cases: they build the same
session, select a window, and either draw its plan or run its pass. The
feature entry points are thin presets over this instrument, not separate
implementations:

- `scripts/manual-verification/policy/features/cleaning/view_window_plan.py`
  runs `--preset plan`;
- `scripts/manual-verification/policy/features/cleaning/clean_window.py` runs
  `--preset clean`.

A session is reproducible: `--seed` reopens the scene, and `--spawn x,y` or
`--spawn approach --window <id>` reopens the position. `--headless` builds and
writes the summary without a window.

**No acceptance has happened.** No owner verdict is recorded for any case in any
feature's `manual-verification.md`. Earlier claims that a case was "accepted"
were agents reporting their own runs; they are false positives. A test, a
recording, or a report is not a verdict, and the removal of a backend does not
carry one forward.

## What an automated pass does not mean

- It does not mean the change is correct. A focused test proves its assertion
  and nothing else.
- It does not replace CI. Canonical CI is the merge authority, and it runs the
  complete tiers.
- It does not approve a result. A policy qualification result is produced by a
  policy qualification run and read against
  [the product requirements](../../prd.md#acceptance), never by CI. Manual
  verification accepts one change and produces a verdict; evaluation measures
  one candidate over a frozen policy qualification suite and publishes a rate,
  so the instrument and the results it stores belong to the
  [evaluation epic](../../evaluation/README.md).
