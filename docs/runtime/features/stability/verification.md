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

- Entry point: `scripts/verification/runtime/features/stability/`
- Artifact: `artifacts/verification/runtime/features/stability/<name>/`
- Verdict: kept with the artifact, accepted or a correction that names the case.

No entry point exists yet. The first one lands with the case that needs it;
until then this list is run by hand, without a recording.
