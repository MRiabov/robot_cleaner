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

## Evidence

The scripts exist today under `scripts/robot/`; they move to
`scripts/verification/simulation/hardware-definition/` when that tree exists.

- `render_genesis_robot.py` renders the URDF geometry review.
- `evaluate_genesis_wheel_motion.py` runs and renders the fixed-seed
  wheel-motion review, covering travel and stopping.
- `evaluate_genesis_articulation_motion.py` runs the articulation review.
- `evaluate_genesis_elastic_mast.py` writes the passive-bending review bundle.
- `demonstrate_genesis_robot_brush.py` runs the focused brush-contact case.
- Verdict: kept with the artifact, accepted or a correction that names the case.
