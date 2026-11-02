"""Derive the packaging study's base mass, centre, and tank values.

Backs the robot base internal mass arrangement study. The result is written
beside this script as `results.json`, so another derivation can read it instead
of recomputing the sum.

Run:

    uv run --locked python scripts/numeric-derivation/hardware/research/base_internal_mass_arrangement/derive.py \
        --mass-study <study.json>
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
    MassStudy,
)
from robot_cleaner.runtime.features.stability.models import Point3D  # noqa: E402


def load_mass_study(path: Path) -> MassStudy:
    """Read the packaging study's input file."""
    return MassStudy.model_validate_json(path.read_text(encoding="utf-8"))


def base_mass_kg(study: MassStudy) -> float:
    """Return the empty base mass: the sum of the study's point masses."""
    return sum(component.mass_kg for component in study.components)


def base_center_m(study: MassStudy) -> Point3D:
    """Return the empty base centre of mass, weighted by the point masses."""
    mass_kg = base_mass_kg(study)
    return Point3D(
        x_m=sum(c.mass_kg * c.center_m[0] for c in study.components) / mass_kg,
        y_m=sum(c.mass_kg * c.center_m[1] for c in study.components) / mass_kg,
        z_m=sum(c.mass_kg * c.center_m[2] for c in study.components) / mass_kg,
    )


def tank_center_m(study: MassStudy) -> Point3D:
    """Return the water's centre, the study's tank shell position."""
    shell = next(c for c in study.components if c.id == "tank_shell")
    x_m, y_m, z_m = shell.center_m
    return Point3D(x_m=x_m, y_m=y_m, z_m=z_m)


def tank_mass_kg(study: MassStudy) -> float:
    """Return the full-tank water mass from usable volume and density."""
    return study.tank.usable_capacity_l * study.tank.water_density_kg_per_l


def mass_results(study: MassStudy) -> MassResults:
    """Return the cached result for the packaging study."""
    base_center = base_center_m(study)
    tank_center = tank_center_m(study)
    mast_base_x, mast_base_y, mast_base_z = study.mast_cases.travel.base_m
    return MassResults(
        derived_at=date.today(),
        revision=study.revision,
        base_mass_kg=base_mass_kg(study),
        base_center_m=(base_center.x_m, base_center.y_m, base_center.z_m),
        tank_mass_kg=tank_mass_kg(study),
        tank_center_m=(tank_center.x_m, tank_center.y_m, tank_center.z_m),
        mast_mass_kg=study.mast_cases.travel.mass_kg,
        head_mass_kg=study.mast_cases.head_mass_kg,
        travel_length_m=study.mast_cases.travel.length_m,
        cleaning_length_m=study.mast_cases.cleaning.length_m,
        mast_base_m=(mast_base_x, mast_base_y, mast_base_z),
    )


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mass-study",
        type=Path,
        required=True,
        help="the packaging study's input file",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the derived values after writing the cache",
    )
    arguments = parser.parse_args(argv)

    study = load_mass_study(arguments.mass_study)
    results = mass_results(study)
    destination = Path(__file__).with_name("results.json")
    destination.write_text(results.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if arguments.show:
        from hardware.research.base_internal_mass_arrangement.report import show

        show(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
