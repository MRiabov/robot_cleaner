"""Prepare the curated professional M8 residential texture catalog."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.simulation.infrastructure.rendering.runtime_profile import (
    RuntimeRenderProfile,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    prepare_polyhaven_residential_textures,
)


def main() -> int:
    parser = ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-polyhaven-residential-textures-v2.json"
        ),
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--profile",
        type=RuntimeRenderProfile,
        choices=tuple(RuntimeRenderProfile),
        default=RuntimeRenderProfile.DEVELOPMENT,
    )
    arguments = parser.parse_args()
    catalog = prepare_polyhaven_residential_textures(
        arguments.manifest, arguments.output_dir, arguments.profile
    )
    print(
        f"prepared {len(catalog.textures)} Poly Haven texture sets for "
        f"{catalog.renderer_profile.value} at {arguments.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
