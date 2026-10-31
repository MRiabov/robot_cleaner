# Stability verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case |
| --- |
| Acceptable input returns usable limits |
| An adverse input refuses the pose and allows nothing |
| Given more adverse wind, when the pose is held, then the margin cannot improve |
| Given a reported yaw limit, when the wind reverses, then the limit stays symmetric |

## Evidence

`scripts/robot/render_stability_review.py` writes the fixed-seed stability
review artifacts, with the pose set at each wind and slope case. It is the
frozen Genesis reference; the backend-neutral entry point lives at
`scripts/verification/runtime/features/stability/` when that tree exists.

The cases are set by the scenario: wind at the envelope, a slope at the limit,
and the reversal, rather than waiting for the condition to occur.
