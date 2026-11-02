"""Print the stability parameter audit and write the cached result.

Backs the versioned stability parameter file. Each physical setting is printed
beside the packaging study's value; each assumption is printed with the origin
the tree names, or `no origin named` where it names none.

Run:

    uv run --locked python scripts/numeric-derivation/runtime/features/stability/derive.py \
        --mass-results <study results.json> \
        --stability-parameters <parameters.json>
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

NUMERIC_DERIVATION_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(NUMERIC_DERIVATION_ROOT))

from hardware.research.base_internal_mass_arrangement.models import (  # noqa: E402
    MassResults,
)
from hardware.research.mast_reach_limits.models import (  # noqa: E402
    PROPOSED_SUPPORT_POINTS,
)

from robot_cleaner.runtime.features.stability.evaluator import (  # noqa: E402
    load_stability_parameters,
)
from robot_cleaner.runtime.features.stability.models import (  # noqa: E402
    Point3D,
    StabilityParameters,
    SupportPoint,
)
from robot_cleaner.simulation.hardware_definition.mass_components import (  # noqa: E402
    MassComponent,
)
from runtime.features.stability.models import (  # noqa: E402
    Setting,
    SettingScope,
    StabilityResults,
)


def as_point(center: tuple[float, float, float]) -> Point3D:
    """Turn a cached centre into a point."""
    x_m, y_m, z_m = center
    return Point3D(x_m=x_m, y_m=y_m, z_m=z_m)


def mm(point: Point3D) -> str:
    """Print a robot-frame point in millimetres."""
    return (
        f"({point.x_m * 1000:+.0f}, {point.y_m * 1000:+.0f}, "
        f"{point.z_m * 1000:+.0f}) mm"
    )


def study_base_m(results: MassResults) -> Point3D:
    """Return the study's mast base as a point."""
    return as_point(results.mast_base_m)


def component_mass_kg(parameters: StabilityParameters) -> float:
    """Return the dry base mass the gate carries."""
    return sum(component.mass_kg for component in parameters.components)


# The packaging study's zero is the shell's floor, and its shell is 0.18 m tall,
# so its heights are 0.09 m below the chassis frame's own origin.
STUDY_TO_CHASSIS_M = 0.09


def lifted(center: tuple[float, float, float]) -> Point3D:
    """Return a chassis-frame centre in the frame the study measures in."""
    x_m, y_m, z_m = center
    return Point3D(x_m=x_m, y_m=y_m, z_m=z_m + STUDY_TO_CHASSIS_M)


def _center(components: list[MassComponent]) -> tuple[float, float, float]:
    """Return a set of components' mass centre in the chassis frame."""
    mass = sum(component.mass_kg for component in components)
    return (
        sum(component.mass_kg * component.center_m[0] for component in components)
        / mass,
        sum(component.mass_kg * component.center_m[1] for component in components)
        / mass,
        sum(component.mass_kg * component.center_m[2] for component in components)
        / mass,
    )


def _lift_point(point: Point3D) -> Point3D:
    """Return one chassis-frame point in the frame the study measures in."""
    return Point3D(x_m=point.x_m, y_m=point.y_m, z_m=point.z_m + STUDY_TO_CHASSIS_M)


def support_line(points: tuple[SupportPoint, ...]) -> str:
    """Summarise the front and rear support lines as x and half-track."""
    front = [p for p in points if p.x_m > 0.0]
    rear = [p for p in points if p.x_m < 0.0]
    return (
        f"front {max(p.x_m for p in front):.3f}/{max(abs(p.y_m) for p in front):.3f} "
        f"rear {min(p.x_m for p in rear):.3f}/{max(abs(p.y_m) for p in rear):.3f}"
    )


def mast_masses(parameters: StabilityParameters) -> str:
    """Print the mast cases the gate carries, lightest first."""
    masses = sorted(case.mass_kg for case in parameters.mast_cases.values())
    return " / ".join(f"{mass:g} kg" for mass in masses)


def physical_settings(
    parameters: StabilityParameters, results: MassResults
) -> tuple[Setting, ...]:
    """Return the settings the packaging study can answer."""
    retracted_m = results.travel_length_m
    chassis_center = _center(
        [
            component
            for component in parameters.components
            if component.body == "chassis"
        ]
    )
    base_center = _center(list(parameters.components))
    return (
        Setting(
            scope=SettingScope.PHYSICAL,
            name="base mass",
            declared=f"{component_mass_kg(parameters):.3f} kg",
            study=f"{results.base_mass_kg:.3f} kg",
            origin=(
                "the study's components plus the two front-wheel swivels, the "
                "elevated camera mast, and the stabilizer build"
            ),
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="base centre",
            declared=mm(lifted(base_center)),
            study=mm(as_point(results.base_center_m)),
            origin="the study draws the legs stowed; the gate counts them deployed",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="chassis-rigid centre",
            declared=mm(lifted(chassis_center)),
            study=mm(as_point(results.base_center_m)),
            origin="the study's components without wheels and stabilizers",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="tank water",
            declared=f"{parameters.tank_capacity_kg:.3f} kg",
            study=f"{results.tank_mass_kg:.3f} kg",
            origin="the study: usable volume × density",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="tank centre",
            declared=mm(_lift_point(parameters.tank_com_m)),
            study=mm(as_point(results.tank_center_m)),
            origin="the study: tank_shell position",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="mast base",
            declared=mm(_lift_point(parameters.mast_base_m)),
            study=mm(study_base_m(results)),
            origin="the study: travel mast base",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="contracted mast",
            declared=f"{parameters.mast_retracted_length_m:.3f} m",
            study=f"{retracted_m:.3f} m",
            origin="the study: travel mast length",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="maximum stroke",
            declared=f"{parameters.maximum_extension_m:.3f} m",
            study=f"{results.cleaning_length_m - retracted_m:.3f} m",
            origin="the study: cleaning length minus contracted length",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="cleaning head",
            declared=f"{parameters.cleaning_head_mass_kg:.3f} kg",
            study=f"{results.head_mass_kg:.3f} kg",
            origin="the study: mast_cases.head_mass_kg",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="mast cases",
            declared=mast_masses(parameters),
            study=f"{results.mast_mass_kg:g} kg",
            origin="the study quotes one mast mass; three are validation cases",
        ),
        Setting(
            scope=SettingScope.PHYSICAL,
            name="support line",
            declared=support_line(parameters.support_points),
            study=support_line(PROPOSED_SUPPORT_POINTS),
            origin="the reach study proposes this line; review HDL-4",
        ),
    )


def declared_settings(parameters: StabilityParameters) -> tuple[Setting, ...]:
    """Return the settings that are assumptions, not calculations."""
    return (
        Setting(
            scope=SettingScope.DECLARED,
            name="tipping acceleration",
            declared=f"{parameters.minimum_tipping_acceleration_g:.2f} g",
            study="no study value",
            origin="hardware ADR 13: the front edge's 0.10 g requirement",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="minimum support load",
            declared=f"{parameters.minimum_support_load_n:.1f} N",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="maximum yaw",
            declared=f"{parameters.maximum_yaw_rad:.2f} rad",
            study="no study value",
            origin="90 degree mechanism limit; no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="maximum elevation",
            declared=f"{parameters.maximum_elevation_rad:.2f} rad",
            study="no study value",
            origin="90 degree mechanism limit; no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="mobility max extension",
            declared=f"{parameters.mobility_max_extension_m:.2f} m",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="maximum slope",
            declared=f"{parameters.maximum_slope_rad:.2f} rad",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="maximum wind uncertainty",
            declared=f"{parameters.maximum_wind_uncertainty_n:.1f} N",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="wind freshness",
            declared=f"{parameters.wind_freshness_s:.1f} s",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="support freshness",
            declared=f"{parameters.support_freshness_s:.1f} s",
            study="no study value",
            origin="no origin named",
        ),
        Setting(
            scope=SettingScope.DECLARED,
            name="gravity",
            declared=f"{parameters.gravity_mps2:.2f} m/s^2",
            study="no study value",
            origin="physical constant",
        ),
    )


def stability_results(
    parameters: StabilityParameters, results: MassResults
) -> StabilityResults:
    """Return the cached result for the stability parameter file."""
    return StabilityResults(
        derived_at=date.today(),
        parameter_revision=parameters.revision,
        study_revision=results.revision,
        settings=physical_settings(parameters, results) + declared_settings(parameters),
    )


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mass-results",
        type=Path,
        required=True,
        help="the cached packaging study result",
    )
    parser.add_argument(
        "--stability-parameters",
        type=Path,
        required=True,
        help="the stability gate's parameter file",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the tables after writing the cache",
    )
    arguments = parser.parse_args(argv)

    mass = MassResults.model_validate_json(
        arguments.mass_results.read_text(encoding="utf-8")
    )
    parameters = load_stability_parameters(arguments.stability_parameters)
    results = stability_results(parameters, mass)
    destination = Path(__file__).with_name("results.json")
    destination.write_text(results.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if arguments.show:
        from runtime.features.stability.report import show

        show(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
