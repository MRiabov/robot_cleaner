"""Prepare the curated mixed O8 development catalog from Poly Haven sources."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.polyhaven_catalog import (
    prepare_polyhaven_development_catalog,
)


def main() -> int:
    parser = ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("config/procedural-environments/m8-o8-polyhaven-catalog-v1.json"),
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    catalog = prepare_polyhaven_development_catalog(
        arguments.manifest, arguments.output_dir
    )
    imported = sum(asset.prepared.license_id == "CC0-1.0" for asset in catalog.values())
    print(
        f"prepared {imported} imported and {len(catalog) - imported} local-fixture "
        f"families at {arguments.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
