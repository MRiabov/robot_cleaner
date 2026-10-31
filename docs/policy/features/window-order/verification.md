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

## Verdict

No entry point exists. The job-level runs are the corpus executor under
`scripts/qualification/`, which is policy qualification rather than a case-level
check, so these are run by hand until a case script exists.

It belongs at `scripts/verification/policy/features/window-order/` when it does.
