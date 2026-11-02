"""Human-readable output for the mast reach derivation.

`derive.py` writes `results.json` and imports this module only when `--show`
is passed.
"""

from __future__ import annotations

from hardware.research.mast_reach_limits.models import (
    DOCUMENTED_ROWS,
    TOLERANCE_M,
    ReachResults,
    ReachRow,
    StudyMachine,
)


def describe(machine: StudyMachine) -> None:
    """Print every input and the file or section it came from."""
    parameters = machine.parameters
    mass_kg = sum(component.mass_kg for component in parameters.components)
    tank = parameters.tank_com_m
    print("inputs")
    print(
        f"  base mass        {mass_kg:8.3f} kg   "
        f"{len(parameters.components)} mass components"
    )
    print(
        f"  chassis height   {parameters.chassis_height_m:8.3f} m   "
        "chassis frame above the support plane"
    )
    print(
        f"  tank water       {parameters.tank_capacity_kg:8.3f} kg   "
        "the tank shell's capacity"
    )
    print(
        f"  tank centre      {tank.x_m * 1000:+7.1f} {tank.y_m * 1000:+7.1f} "
        f"{tank.z_m * 1000:+7.1f} mm   chassis frame"
    )
    print(
        f"  cleaning head    {parameters.cleaning_head_mass_kg:8.3f} kg   "
        "the gate's head mass"
    )
    print(
        f"  contracted mast  {parameters.mast_retracted_length_m:8.3f} m   "
        "the gate's retracted length"
    )
    print(
        f"  maximum stroke   {parameters.maximum_extension_m:8.3f} m   "
        "the gate's stroke"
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


def show(machine: StudyMachine, reach: ReachResults) -> None:
    """Print the inputs and the table."""
    describe(machine)
    print_rows(reach.rows)
