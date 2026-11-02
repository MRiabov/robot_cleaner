"""Human-readable output for the mast reach derivation.

`derive.py` writes `results.json` and imports this module only when `--show`
is passed.
"""

from __future__ import annotations

from hardware.research.base_internal_mass_arrangement.models import MassResults
from hardware.research.mast_reach_limits.models import (
    DOCUMENTED_ROWS,
    TOLERANCE_M,
    ReachResults,
    ReachRow,
    StudyMachine,
)


def describe(results: MassResults, machine: StudyMachine) -> None:
    """Print every input and the file or section it came from."""
    parameters = machine.parameters
    center_x, center_y, center_z = results.base_center_m
    tank_x, tank_y, tank_z = results.tank_center_m
    print("inputs")
    print(
        f"  base mass        {results.base_mass_kg:8.3f} kg   "
        f"cached study result, {results.revision}"
    )
    print(
        f"  base centre      {center_x * 1000:+7.1f} {center_y * 1000:+7.1f} "
        f"{center_z * 1000:+7.1f} mm   cached study result, {results.revision}"
    )
    print(
        f"  tank water       {results.tank_mass_kg:8.3f} kg   "
        f"cached study result, {results.revision}"
    )
    print(
        f"  tank centre      {tank_x * 1000:+7.1f} {tank_y * 1000:+7.1f} "
        f"{tank_z * 1000:+7.1f} mm   cached study result, {results.revision}"
    )
    print(
        f"  cleaning head    {results.head_mass_kg:8.3f} kg   "
        f"cached study result, {results.revision}"
    )
    print(
        f"  contracted mast  {parameters.mast_retracted_length_m:8.3f} m   "
        f"cached study result, {results.revision}"
    )
    print(
        f"  maximum stroke   {parameters.maximum_extension_m:8.3f} m   "
        f"cached study result, {results.revision}"
    )
    print(
        f"  clearance        {machine.clearance_m:8.3f} m   "
        "required centre-of-mass clearance, study section Reproduce"
    )
    print(
        f"  front support    {max(p.x_m for p in parameters.support_points):8.3f} m   "
        "proposed front line, study section Reproduce"
    )
    print(
        f"  rear support     {min(p.x_m for p in parameters.support_points):8.3f} m   "
        "proposed rear line, study section Reproduce"
    )
    print()


def print_rows(rows: tuple[ReachRow, ...]) -> None:
    """Print the computed and documented columns side by side."""
    print(
        f"{'elevation':>9}  {'stroke':>7} {'doc':>6} {'delta':>7}  "
        f"{'mast':>6}  {'brush':>7}  {'reach':>7}"
    )
    for row in rows:
        documented = DOCUMENTED_ROWS[row.elevation_deg]
        print(
            f"{row.elevation_deg:>9.0f}  {row.stroke_m:>7.2f} "
            f"{documented.stroke_m:>6.2f} "
            f"{row.stroke_m - documented.stroke_m:>+7.2f}  "
            f"{row.mast_length_m:>6.2f}  {row.brush_height_m:>7.2f}  "
            f"{row.horizontal_reach_m:>7.2f}"
        )
        if abs(row.stroke_m - documented.stroke_m) > TOLERANCE_M:
            print(
                f"{'':>9}  documented geometry: mast {documented.mast_length_m:.2f}  "
                f"brush {documented.brush_height_m:.2f}  "
                f"reach {documented.horizontal_reach_m:.2f}"
            )


def show(results: MassResults, machine: StudyMachine, reach: ReachResults) -> None:
    """Print the inputs and the table."""
    describe(results, machine)
    print_rows(reach.rows)
