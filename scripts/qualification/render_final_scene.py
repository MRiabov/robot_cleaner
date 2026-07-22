#!/usr/bin/env python3
"""Materialize locked assets and render one integrated non-flat M8 scene."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    render_m8_final_scene,
)
from scripts.assets.asset_store import (
    primary_checkout,
    repository_root,
)
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    materialize_m8_final_scene_assets,
)


def main() -> int:
    parser = ArgumentParser()
    add_m8_final_asset_arguments(parser)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=float, default=3.0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument(
        "--specification",
        type=Path,
        help=(
            "Exact ResidentialSceneSpec to render; its seed/profile/grade replace "
            "the generator arguments."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-8/final-scene"),
    )
    arguments = parser.parse_args()

    root = repository_root()
    primary = primary_checkout(root)
    configure_logging(primary / "artifacts/development/asset-store/application.jsonl")
    assets = materialize_m8_final_scene_assets(arguments)
    specification = (
        ResidentialSceneSpec.model_validate_json(
            arguments.specification.read_text(encoding="utf-8")
        )
        if arguments.specification is not None
        else None
    )
    seed = specification.seed if specification is not None else arguments.seed
    profile = (
        specification.profile_id if specification is not None else arguments.profile
    )
    frontage_grade_deg = (
        specification.terrain_profile.frontage_grade_deg
        if specification is not None
        else arguments.frontage_grade_deg
    )
    result = render_m8_final_scene(
        seed,
        profile,
        frontage_grade_deg,
        arguments.output_dir,
        texture_catalog=assets.texture_catalog,
        o7_asset_root=assets.o7_asset_root,
        o8_asset_root=assets.o8_asset_root,
        o8_catalog_profile=arguments.o8_profile,
        resolution=(arguments.width, arguments.height),
        specification=specification,
    )
    print(result)  # noqa: T201 - command result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
