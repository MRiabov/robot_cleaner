# Window order verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case |
| --- |
| A job with unreachable panes skips them and continues |
| A refused pane is recorded and the job continues |
| Replaying the events reproduces statuses and summary |
| A pane claimed by two windows is refused |
| A second-pass pane follows the pending panes |

## Evidence

- Entry point: `scripts/verification/policy/features/window-order/`
- Artifact: `artifacts/verification/policy/features/window-order/<name>/`
- Verdict: kept with the artifact, accepted or a correction that names the case.

No entry point exists yet. The first one lands with the case that needs it;
until then this list is run by hand, without a recording.
