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
spawn, the mast pose, the lead of the applied pose over the measured one and
whether an axis is blocked, the brush's position in the scene, and the brush
compression. Every session writes a summary, which carries the final
measurement, and a JSONL event log beside the entry point.

The review keys extend the driving vocabulary; `C` is the one driving key the
review takes over, for the copied diagnostics:

| Key | Effect |
| --- | --- |
| `R` | Reset the scene: rebuild the machine at the session's opening pose and resume, at any time and after an episode ends; the selected window is kept |
| `T`, `F` | Shove the chassis about the roll or pitch axis, so the IMU sees a real attitude change |
| `N` | Select the next window by distance from the chassis |
| `P` | Plan the selected window at its working position and draw the plan in the scene |
| `Y` | Place the chassis at the selected window's working position, without cleaning |
| `G` | Place the chassis there, deploy the supports, and run the window's whole pass |
| `C` | Copy the review's diagnostics to the clipboard, and print the same block |

The copied block names the seed, the profile, how the machine spawned, the
selected window, the scene revisions, the worktree and commit the code was read
from, the machine's position and heading, where the camera looks, and the
invocation that reopens the same draw from that worktree. The block also goes to
the terminal, so a session with no clipboard tool still has it.

The window starts with its panel collapsed to one line, because a readout plus
the whole control legend covers most of the scene once the machine is close to
it. `H` walks the panel a press further: collapsed, then hidden entirely, then
expanded, then collapsed again. Hiding it hides the measured readout too, so a
frame can be looked at without numbers over it.

While the mast owns the machine the window draws two spheres at the brush: the
yellow one is where the rigid kinematics put the brush for the pose the servos
are chasing, and the red one is where the tuft tips actually are. The gap
between them is the lead of the actuator command plus the tracking error a
person would otherwise have to infer, and drawing it changes nothing about the
step. A gap that reaches the lead bound and stays there is a blocked mast axis:
the readout names it, and the machine keeps taking the next key so the brush can
be backed off. When the gap is at the bound, releasing a key or reversing it
re-bases the yellow sphere onto the red one, because a lead at its bound is a
press and it exists only while a mast velocity command keeps pushing in the same
direction. A reversal therefore moves the brush on the next tick instead of
first spending the gap the reviewer can see.

The view starts behind the machine at a distance that keeps both the machine and
the window it faces in frame. Left-drag orbits it, right-drag pans what is being
looked at, the wheel zooms between one and forty metres, and `Z` puts the view
back behind the machine at its starting distance. Panning moves the scene with
the cursor rather than the camera, so a drag carries the picture the way a hand
would.

Mobility and mast operation are mutually exclusive, so the drive keys carry the
brush while the mast owns the machine, and they carry it through the space the
person is looking at: `W`/`S` send it forward and back, `A`/`D` move it left and
right, and `Space` and a control key raise and lower it. The adapter solves the
joint rates from the brush's measured forward kinematics, so a key names a
direction of travel rather than an actuator to turn, and the readout reports
where the brush actually is. The letter keys (`J`/`L`, `I`/`K`, `U`/`O`) still
move one joint directly when that joint has to be looked at on its own. `Space`
stops the machine everywhere else, and `X` stops in mast operation too. `0`
walks the mast to its home pose and holds it there. `M` toggles between the
two: it enters mast operation from mobility and returns to mobility from it. `C`
straightens the heading in mobility.

An episode ends cleanly rather than with a traceback. If an actuator command is
refused where it cannot succeed, the loop stops, the failure is named in the
readout and the session log, and the window keeps drawing over the paused
machine. `B` rebuilds the machine at the pose the episode opened on, so a
reviewer who just watched the machine tip over can run the next case without
restarting the process. The same recovery is what a refused mast entry needs:
the supports stay deployed in `STABILIZING`, where the gate authorizes no mast
actuator command, so `M` parks the mast as a setup action and retracts the
outriggers back to mobility, and a second `M` retries the entry once the machine
is steady.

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

The chassis anchor holds the chassis where it stands. Mast entry engages a weld
between the chassis and the world frame, and the weld's target is the chassis
pose measured at that moment, so engaging the anchor never moves the machine;
any drive actuator command releases it. The target is not the compiled spawn
pose: a weld left there pulled a machine that had driven `1.1 m` away back
across that distance in two control ticks, through the wheels and the ground,
which read as a teleport into the terrain.

A placement rebuilds the machine at the new pose, so the new pose is the
episode's opening pose that `B` returns to. The review window and the recorder
are rebound to the rebuilt machine. If the planned working position puts the
pads on ground higher than the wheel plane, the deployment stalls below the
`0.24 m` interlock; the instrument prints that refusal and retries closer to the
approach, because a support that cannot carry the mast is not a working
position. A stand-off the reviewer named is never overridden.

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
