# The articulated robot verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case |
| --- |
| Wheel-driven travel |
| Stopping |
| Articulation |
| Brush contact |
| Passive mast bending |
| The failure that matters: motion that is not caused by the mechanism |

## Verdict

No entry point exists. The mechanism cases run on the P0 backend through the
backend-neutral entry points that [file trees](file-trees.md) names, and they
live at `scripts/verification/simulation/hardware-definition/` when that tree
exists. The Genesis scripts under `scripts/robot/` are a frozen reference and
never accept a mechanism case
([hardware ADR 09](../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).

The verdict is kept with the recorded output: accepted, or a correction that
names the case.
