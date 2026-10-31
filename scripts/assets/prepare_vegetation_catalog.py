"""Acquire and prepare the pinned CC0 O7 bush, hedge, and vine catalog."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.vegetation_assets import (
    prepare_o7_vegetation_catalog,
)


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-8/o7-imported-vegetation-catalog"),
    )
    arguments = parser.parse_args()
    catalog = prepare_o7_vegetation_catalog(arguments.manifest, arguments.output_dir)
    print(arguments.output_dir / "o7-vegetation-catalog.json")
    print(f"prepared {len(catalog.assets)} imported vegetation variants")


if __name__ == "__main__":
    main()
