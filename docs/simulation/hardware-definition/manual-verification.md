# The articulated robot manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| Wheel-driven travel | Not run |
| Stopping | Not run |
| Articulation | Not run |
| Brush contact | Not run |
| Passive mast bending | Not run |
| The failure that matters: motion that is not caused by the mechanism | Not run |

## Verdict

The interactive entry point is
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`.
It drives the MuJoCo robot through `RuntimeController` with `w`, `a`, `s`, `d`,
stop, and `q`; `m` deploys both outriggers to `0.30 m` at `0.12 m/s` and enters
mast operation, and `j`, `l`, `i`, `k`, `u`, `o`, `0`, and `v` articulate and
park the mast. Entry leaves the mast where it is: the pad load the interlock
reads comes from the deployed stance, so no mast pose is commanded and the
telescope moves only when the person moves it. The sequence advances one
presented control tick at a time, so the window shows it instead of showing only
its finished pose. A recorded run is produced with `--scripted --video <path>`
and writes its summary beside the recording.

The wheel-driven travel and stopping cases are measured; the articulation,
brush-contact, passive-mast, and motion-not-caused-by-the-mechanism cases are
**not yet accepted**, because the owner has not watched the recording and
recorded a verdict. No case here has ever been accepted: earlier claims were
agents reporting their own runs, and they are false positives. The mechanism
currently uses the URDF's five spring stations for telescoping runs and the
26-segment reduced beam for the compliance measurement; the mechanism
description needs the reduced beam on a telescope before the mechanism case can
close. The legacy backend's scripts were deleted with that backend and never
accepted a mechanism case
([hardware ADR 09](../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).

A recording draws one geometry per part, and it is the one the solver touches,
so the seams at the telescope joints are the telescope itself. A seam is a
correction to the mechanism description, not to the picture
([the MuJoCo backend](../backend-mujoco.md)).

The verdict is kept with the recorded output: accepted, or a correction that
names the case.

The same machine, in a generated residential scene and at a random position, is
driven from `scripts/manual-verification/review_scene.py`. Its readout reports
the measured tilt, both support loads, both outrigger extensions and whether
each deployed lock is engaged, the chassis rise since spawn, the mast pose, and
the brush
compression, so the mount, lock, elevation-limit, and brush-contact cases are
seen on one instrument rather than one script per case
([manual verification](../../general-architecture/verification/manual-verification.md#the-live-review-instrument)).
`drive_robot.py` remains the runtime-authority entry point.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
