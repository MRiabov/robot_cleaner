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
| A route into a no-go region is refused | Not run |
| Low confidence and stale input refuse a route | Not run |
| A route inside the stop buffer is refused | Not run |
| A frame mismatch transforms nothing | Not run |
| A fault or lost connection stops in place | Not run |

## Verdict

`scripts/robot/control_final_scene.py` drives by hand in the integrated scene,
which reaches the job site edge and the stop. There is no entry point for an
autonomous route, because the route was never delivered.

The entry point lives at
`scripts/manual-verification/policy/features/navigation/` when that tree exists,
and it is backend-neutral; the Genesis script named above is the frozen
reference.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
