#!/usr/bin/env python3
"""Materialize locked assets and render one integrated non-flat M8 scene."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.simulation.assets.distributed_catalog import materialize_o8_catalog
from robot_cleaner.simulation.assets.store import (
    R2Credentials,
    fetch_manifest,
    load_manifest,
    load_store_config,
    make_r2_client,
    materialized_pack_root,
)
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
    load_prepared_texture_catalog,
)
from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    render_m8_final_scene,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from robot_cleaner.simulation.openusd.vegetation_assets import (
    prepare_o7_vegetation_catalog,
)
from scripts.assets.asset_store import (
    credential_files,
    primary_checkout,
    repository_root,
)


def materialize_final_scene_assets(
    *,
    root: Path,
    primary: Path,
    texture_manifest_path: Path,
    o8_manifest_path: Path,
    o7_source_manifest_path: Path,
    cache_root: Path,
    o7_asset_root: Path | None,
    o8_catalog_profile: O8CatalogProfile,
) -> tuple[PreparedResidentialTextureCatalog, Path, Path]:
    """Fetch and prepare the exact shared asset inputs for an O1--O9 run."""
    configure_logging(primary / "artifacts/development/asset-store/application.jsonl")
    store = load_store_config(root / "config/assets/r2-development-v1.json")
    texture_manifest = load_manifest(texture_manifest_path)
    o8_manifest = load_manifest(o8_manifest_path)
    if texture_manifest.store != store or o8_manifest.store != store:
        raise ValueError("ASSET_STORE_CONFIG_MANIFEST_MISMATCH")
    client = make_r2_client(R2Credentials(_env_file=credential_files(root)))
    fetch_manifest(client=client, manifest=texture_manifest, output_root=cache_root)
    texture_root = materialized_pack_root(
        output_root=cache_root, manifest=texture_manifest
    )
    texture_catalog = load_prepared_texture_catalog(
        texture_root / "prepared-texture-catalog.json"
    )
    o8_root = materialize_o8_catalog(
        client=client,
        manifest=o8_manifest,
        output_root=cache_root,
        profile=o8_catalog_profile,
    )
    o7_root = o7_asset_root or cache_root / "m8-o7-imported-vegetation-v2"
    if not (o7_root / "o7-vegetation-catalog.json").is_file():
        prepare_o7_vegetation_catalog(o7_source_manifest_path, o7_root)
    return texture_catalog, o7_root, o8_root


def main() -> int:
    parser = ArgumentParser()
    parser.add_argument(
        "--texture-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-residential-textures-development-v1.json"),
    )
    parser.add_argument(
        "--o8-profile",
        type=O8CatalogProfile,
        choices=tuple(O8CatalogProfile),
        default=O8CatalogProfile.QUICK_PIPELINE_REVIEW,
    )
    parser.add_argument(
        "--o8-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-o8-development-v1.json"),
    )
    parser.add_argument(
        "--o7-source-manifest",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
        ),
    )
    parser.add_argument("--o7-asset-root", type=Path)
    parser.add_argument("--cache-root", type=Path)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=float, default=3.0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-8/final-scene"),
    )
    arguments = parser.parse_args()

    root = repository_root()
    primary = primary_checkout(root)
    cache_root = arguments.cache_root or primary / "data/distributed-assets"
    texture_catalog, o7_root, o8_root = materialize_final_scene_assets(
        root=root,
        primary=primary,
        texture_manifest_path=arguments.texture_manifest,
        o8_manifest_path=arguments.o8_manifest,
        o7_source_manifest_path=arguments.o7_source_manifest,
        cache_root=cache_root,
        o7_asset_root=arguments.o7_asset_root,
        o8_catalog_profile=arguments.o8_profile,
    )
    result = render_m8_final_scene(
        arguments.seed,
        arguments.profile,
        arguments.frontage_grade_deg,
        arguments.output_dir,
        texture_catalog=texture_catalog,
        o7_asset_root=o7_root,
        o8_asset_root=o8_root,
        o8_catalog_profile=arguments.o8_profile,
        resolution=(arguments.width, arguments.height),
    )
    print(result)  # noqa: T201 - command result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
