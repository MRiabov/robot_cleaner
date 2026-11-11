"""Print the mast stroke table and write the cached result.

Backs `docs/hardware/research/computation/mast-reach-limits/README.md`, section "The Stroke
At Each Angle". Run it after a mass or support constant changes; the table
shows the computed stroke beside the documented one.

The machine it evaluates is the shipped parameter set, whose mass rows come from
the machine's one mass list. The document's table is kept beside the computed one
so the difference is visible rather than implied.

Run:

    uv run --locked python scripts/numeric-derivation/hardware/research/mast_reach_limits/derive.py \
        --stability-parameters <parameters.json>
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import date
from pathlib import Path

NUMERIC_DERIVATION_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(NUMERIC_DERIVATION_ROOT))

from hardware.research.mast_reach_limits.models import (  # noqa: E402
    DOCUMENTED_ROWS,
    PROPOSED_SUPPORT_POINTS,
    REQUIRED_CLEARANCE_M,
    ReachResults,
    ReachRow,
    StudyMachine,
)
from robot_cleaner.runtime.features.stability.evaluator import (  # noqa: E402
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.runtime.features.stability.models import (  # noqa: E402
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileType,
)


def study_machine(stability_parameters_path: Path) -> StudyMachine:
    """Build the studied machine from the shipped gate parameters."""
    shipped = load_stability_parameters(stability_parameters_path)
    parameters = shipped.model_copy(
        update={
            "revision": "mast-reach-limits-study",
            "support_points": PROPOSED_SUPPORT_POINTS,
        }
    )
    return StudyMachine(parameters=parameters, clearance_m=REQUIRED_CLEARANCE_M)


def stability_input(
    parameters: StabilityParameters, elevation_deg: float, extension_m: float
) -> StabilityInput:
    """Build the gate's input at full tank, zero wind, and zero slope."""
    return StabilityInput(
        evaluated_at_s=1.0,
        extension_m=extension_m,
        yaw_rad=0.0,
        elevation_rad=math.radians(elevation_deg),
        mast_case=MastMassCase.DESIGN,
        tank_fill_fraction=1.0,
        tilt_observed_at_s=1.0,
        support_observed_at_s=1.0,
        support_loads=tuple(
            SupportLoad(support_id=p.support_id, load_n=p.minimum_load_n)
            for p in parameters.support_points
        ),
        wind=WindProfile(
            wind_profile_type=WindProfileType.MEAN,
            observed_at_s=1.0,
            started_at_s=0.0,
            mean_force_n=0.0,
        ),
    )


def maximum_stroke_m(machine: StudyMachine, elevation_deg: float) -> float:
    """Return the largest extension whose centre of mass stays inside the line."""
    parameters = machine.parameters
    evaluator = StabilityEvaluator(parameters)
    limit_m = max(p.x_m for p in parameters.support_points) - machine.clearance_m
    steps = round(parameters.maximum_extension_m * 100.0)
    best_m = 0.0
    for step in range(steps + 1):
        extension_m = step / 100.0
        inputs = stability_input(parameters, elevation_deg, extension_m)
        if evaluator.projected_center_of_mass(inputs).x_m > limit_m:
            break
        best_m = extension_m
    return best_m


def reach_row(machine: StudyMachine, elevation_deg: float) -> ReachRow:
    """Return the stroke and the geometry it produces at one elevation."""
    parameters = machine.parameters
    stroke_m = maximum_stroke_m(machine, elevation_deg)
    mast_length_m = parameters.mast_retracted_length_m + stroke_m
    elevation_rad = math.radians(elevation_deg)
    return ReachRow(
        elevation_deg=elevation_deg,
        stroke_m=stroke_m,
        mast_length_m=mast_length_m,
        brush_height_m=parameters.chassis_height_m
        + parameters.mast_base_m.z_m
        + mast_length_m * math.sin(elevation_rad),
        horizontal_reach_m=mast_length_m * math.cos(elevation_rad),
    )


def reach_results(machine: StudyMachine) -> ReachResults:
    """Return the cached result for every documented elevation."""
    return ReachResults(
        derived_at=date.today(),
        rows=tuple(reach_row(machine, angle) for angle in DOCUMENTED_ROWS),
    )


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stability-parameters",
        type=Path,
        required=True,
        help="the stability gate's parameter file",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the inputs and table after writing the cache",
    )
    arguments = parser.parse_args(argv)

    machine = study_machine(arguments.stability_parameters)
    reach = reach_results(machine)
    destination = Path(__file__).with_name("results.json")
    destination.write_text(reach.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if arguments.show:
        from hardware.research.mast_reach_limits.report import show

        show(machine, reach)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
