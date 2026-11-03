# Command authorization manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| A fresh physical mode lets drive reach the adapter | Not run |
| Given a stale actuator command, when it arrives, then nothing reaches the adapter | Not run |
| Given one outrigger under load, a mast actuator command is refused | Not run |
| Given deployed outriggers, a drive actuator command is refused | Not run |
| Given a replayed sequence, when it arrives, then it is refused | Not run |
| A remote operator without control is refused | Not run |
| Given an active emergency stop, any actuator command is refused | Not run |

## Verdict

The backend-neutral entry point lives at
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`.

- `drive_robot.py` drives the articulated MuJoCo robot interactively through
  the runtime, so the approval and refusal cases are reached by driving, not by
  a fixture. `--scripted --video` produces a recorded run with its summary.
- The legacy backend's scripts were deleted with that backend and never accepted
  a case.
- Verdict: kept with the output, accepted or a correction that names the case.
No verdict is recorded, so no case here is accepted; earlier "accepted"
statements were agents reporting their own runs and are false positives.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
