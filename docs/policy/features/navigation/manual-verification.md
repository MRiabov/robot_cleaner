# Navigation manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| Two reachable windows are visited and the job ends inside | Not run |
| The working position clears the building and stands on the ground | Not run |
| A route into a no-go region is refused | Not run |
| Low confidence and stale input refuse a route | Not run |
| A route inside the stop buffer is refused | Not run |
| A frame mismatch transforms nothing | Not run |
| A fault or lost connection stops in place | Not run |

## Verdict

There is no entry point for an autonomous route, because the route was never
delivered. Manual driving exists in the MuJoCo entry point at
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`,
but it does not reach these cases.

No case here has ever been accepted; earlier claims were agents reporting their
own runs and are false positives. The entry point will live at
`scripts/manual-verification/policy/features/navigation/` when that tree exists,
and it is backend-neutral.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
