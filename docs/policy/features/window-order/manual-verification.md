# Window order manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| A job with panes the policy cannot work skips them and continues | Not run |
| A scene-declared manual pane is not a policy skip | Not run |
| The workable window face decision agrees with the owner | Not run |
| A refused pane is recorded and the job continues | Not run |
| Replaying the events reproduces statuses and summary | Not run |
| A pane claimed by two windows is refused | Not run |
| A second-pass pane follows the pending panes | Not run |
| A front-elevation-only job counts only the front windows | Not run |
| A front-and-backyard job counts the rear windows | Not run |
| A window discovered after the job starts joins the queue | Not run |

## Verdict

No entry point exists. The job-level runs are the corpus executor under
`scripts/qualification/`, which is policy qualification rather than a case-level
check, so these are run by hand until a case script exists.

It belongs at `scripts/manual-verification/policy/features/window-order/` when
it does.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
