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
| A rectangular pane completes inside its bounds | Not run |
| The fixed-rule pass cleans each face of a multi-face window from its own working position | Not run |
| A refused assessment stops motion, and a resume reauthorizes water | Not run |
| Contact loss, force, and e-stop reach named outcomes | Not run |
| A path outside the pane is refused | Not run |
| An abnormal-soiling region is bounded | Not run |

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
at least one multi-face window — a front and two cheeks at `45` degrees — with
each face worked from its own position. The sign-off is the last step, not a
criterion checked alongside the faces; a single face is never presented for
acceptance.

The entry points live at `scripts/manual-verification/policy/features/cleaning/`
when that tree exists.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
