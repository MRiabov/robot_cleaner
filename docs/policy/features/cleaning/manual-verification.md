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
| A refused assessment stops motion, and a resume reauthorizes water | Not run |
| Contact loss, force, and e-stop reach named outcomes | Not run |
| A path outside the pane is refused | Not run |
| An abnormal-soiling region is bounded | Not run |

## Verdict

The brush-contact case is a mechanism case: it is accepted on the P0 backend,
not from the frozen Genesis script
([hardware ADR 09](../../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)).
The pane sweep itself has no entry point: the cleaning pass was never delivered,
so "a rectangular pane completes inside its bounds" and the cases after it are
run by hand until one exists.

The entry points live at `scripts/manual-verification/policy/features/cleaning/`
when that tree exists.

The run writes to the `artifacts/` directory beside the entry point, and the
owner's verdict is kept there.
