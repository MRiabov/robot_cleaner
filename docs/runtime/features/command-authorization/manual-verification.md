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
| A remote actor without the source is refused | Not run |
| Given an active emergency stop, any actuator command is refused | Not run |

## Verdict

The scripts exist today under `scripts/robot/` as the frozen Genesis reference;
their backend-neutral replacements live at
`scripts/manual-verification/runtime/features/command-authorization/` when that
tree exists.

- `drive_genesis_robot.py` drives the articulated robot interactively through
  the runtime, so the approval and refusal cases are reached by driving, not by
  a fixture.
- `capture_keyboard_evidence.py` captures the teleoperation under Xvfb with
  frames and a summary, which is the output shape these cases need.
- `control_final_scene.py` drives the robot by hand in the integrated scene.
- Verdict: kept with the output, accepted or a correction that names the case.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
