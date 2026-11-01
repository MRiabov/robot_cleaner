# Stability manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| Acceptable input returns usable limits | Not run |
| An adverse input refuses the pose and allows nothing | Not run |
| Given more adverse wind, when the pose is held, then the margin cannot improve | Not run |
| Given a reported yaw limit, when the wind reverses, then the limit stays symmetric | Not run |

## Verdict

`scripts/robot/render_stability_review.py` writes the fixed-seed stability
review outputs, with the pose set at each wind and slope case. Its legacy
simulator dependency is deleted; the backend-neutral entry point lives at
`scripts/manual-verification/runtime/features/stability/` when that tree exists.

The cases are set by the scenario: wind at the envelope, a slope at the limit,
and the reversal, rather than waiting for the condition to occur.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
