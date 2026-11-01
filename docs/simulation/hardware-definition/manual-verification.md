# The articulated robot manual verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case | Status |
| --- | --- |
| Wheel-driven travel | Not run |
| Stopping | Not run |
| Articulation | Not run |
| Brush contact | Not run |
| Passive mast bending | Not run |
| The failure that matters: motion that is not caused by the mechanism | Not run |

## Verdict

No entry point exists. The mechanism cases run on the P0 backend through the
backend-neutral entry points that [file trees](file-trees.md) names, and they
live at `scripts/manual-verification/simulation/hardware-definition/` when that
tree exists. The Genesis scripts under `scripts/robot/` are a frozen reference
and never accept a mechanism case
([hardware ADR 09](../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).

The verdict is kept with the recorded output: accepted, or a correction that
names the case.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
