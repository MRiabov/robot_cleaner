"""Prepare the pinned Poly Haven grass model for M8 lawn dressing."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.simulation.openusd.grass_model import (
    prepare_polyhaven_grass_model,
)


def main() -> int:
    parser = ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("config/procedural-environments/m8-polyhaven-grass-model-v1.json"),
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    prepared = prepare_polyhaven_grass_model(arguments.manifest, arguments.output_dir)
    print(
        f"prepared {prepared.polyhaven_id} as {prepared.asset.triangle_count} triangles "
        f"across {prepared.tile_tuft_count} imported tufts at {arguments.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
