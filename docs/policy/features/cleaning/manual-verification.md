# Cleaning manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| A rectangular pane and its frame complete inside their bounds | Not run |
| The fixed-rule pass cleans each window face of a window with several window faces from its own working position | Not run |
| A refused assessment stops motion, and a resume reauthorizes water | Not run |
| Contact loss, force, and e-stop reach named outcomes | Not run |
| A path outside the pane is refused | Not run |
| An abnormal-soiling region is bounded | Not run |
| The whole-window plan is drawn in the 3D scene, with the next five uncredited strokes brighter | Not run |
| A window the policy returns `WORKABLE` for completes from a position in front of it | Not run |

The plan is seen in the 3D scene, not in a separate drawing. Each stroke is a
line on the pane, coloured by its phase, and the next five uncredited strokes
in plan order — the reward window — are drawn brighter than the rest. The
reader orbits, pans, and zooms the same window the
[scene case](../../../simulation/scene/manual-verification.md) uses, so the plan
can be read from the working position and from the side.

`scripts/manual-verification/policy/features/cleaning/clean_window.py` draws
the same plan in its viewer mode, so the expected plan and the current run are
drawn in one scene. A stroke the run credits leaves the reward window, and the
next uncredited stroke joins it.

The plan-only entry point is
`scripts/manual-verification/policy/features/cleaning/view_window_plan.py`.
Both entry points take the seed, the profile, the window, and the stand-off, so
a view is reproduced rather than remembered. Both are thin presets over the
live review instrument's `--preset plan` and `--preset clean`
([manual verification](../../../general-architecture/verification/manual-verification.md#the-live-review-instrument)):
the interactive session can also plan and run a window with `P` and `G`.

For P1, a window face wider than one working position is drawn with its range
boundaries: the part of the window face each position is expected to clean is a
separate region, and the split is visible in the same scene. The P0 case is one
working position per window face and draws no split.

The run entry point is
`scripts/manual-verification/policy/features/cleaning/clean_window.py`. It takes
the profile, the seed, the window, and the stand-off, so the case is run on more
than the default draw and more than one position. The window is one the policy
returned `WORKABLE` for: in scope, not scene-declared manual, and with a
feasible working position on the ground. The run completes when the result
reports the window's pane coverage at or above the minimum, the head retracted,
and water off; the run writes the job record and a recording, and the recording
is what the owner watches. A run that completes only the default window, or only
one stand-off, fails the case.

The recording's brush view is derived from the pane frame: it sits on the
pane's tangent, `0.45 m` from the carrier, and looks at the carrier, so the bed
is seen edge-on and the gap to the pane is visible. A fixed compass azimuth is
not equivalent. Measured on seed `801`, an azimuth of `0` degrees at the carrier
put the camera `0.20 m` in front of the front wall, looking along it at a `5`
degree depression, and the wall filled the frame. The second view is the window
from the front elevation, at the working elevation, so the same frame shows the
bed and the pane it meets.

## Verdict

The brush-contact case is a mechanism case and it is **not accepted**
([hardware ADR 09](../../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).
No case in this document has ever been accepted; earlier "accepted" statements
were agents reporting their own runs and are false positives. The pane sweep has
an entry point at
`scripts/manual-verification/policy/features/cleaning/clean_window.py`, but the
physical pass over the whole plan is not accepted: the recorded run reached
contact without sweeping the pane. The cases remain open until the owner watches
a run and records a verdict.

The owner is presented a cleaning run only after the fixed-rule pass has cleaned
at least one window with several window faces — a front and two cheeks at `45`
degrees — with each window face worked from its own position. The sign-off is
the last step, not a criterion checked alongside the window faces; a single
window face is never presented for acceptance.

The entry points live at `scripts/manual-verification/policy/features/cleaning/`
when that tree exists.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
