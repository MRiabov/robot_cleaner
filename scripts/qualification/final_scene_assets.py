"""Shared locked-asset materialization for integrated M8 scene commands."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from dataclasses import dataclass
from pathlib import Path

from robot_cleaner.simulation.assets.distributed_catalog import materialize_o8_catalog
from robot_cleaner.simulation.assets.store import (
    R2Credentials,
    fetch_manifest,
    load_manifest,
    load_store_config,
    make_r2_client,
    materialized_pack_root,
    verify_materialized_manifest,
)
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
    load_prepared_texture_catalog,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
    load_o8_asset_catalog,
)
from robot_cleaner.simulation.openusd.vegetation_assets import (
    prepare_o7_vegetation_catalog,
)
from scripts.assets.asset_store import (
    credential_files,
    primary_checkout,
    repository_root,
)


@dataclass(frozen=True)
class M8FinalSceneAssets:
    """Prepared catalogs and roots shared by final render and runtime commands."""

    texture_catalog: PreparedResidentialTextureCatalog
    o7_asset_root: Path
    o8_asset_root: Path


def add_m8_final_asset_arguments(
    parser: ArgumentParser,
    *,
    default_o8_profile: O8CatalogProfile = O8CatalogProfile.QUICK_PIPELINE_REVIEW,
) -> None:
    """Add the common locked-asset inputs to an integrated-scene parser."""
    parser.add_argument(
        "--texture-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-residential-textures-development-v1.json"),
    )
    parser.add_argument(
        "--o8-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-o8-development-v1.json"),
    )
    parser.add_argument(
        "--o8-profile",
        type=O8CatalogProfile,
        choices=tuple(O8CatalogProfile),
        default=default_o8_profile,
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
    parser.add_argument(
        "--offline-assets",
        action="store_true",
        help="Use and hash-verify a complete local cache without R2 credentials.",
    )


def materialize_m8_final_scene_assets(arguments: Namespace) -> M8FinalSceneAssets:
    """Fetch, verify and prepare the locked final-scene asset inputs."""
    root = repository_root()
    primary = primary_checkout(root)
    cache_root = arguments.cache_root or primary / "data/distributed-assets"
    store = load_store_config(root / "config/assets/r2-development-v1.json")
    texture_manifest = load_manifest(arguments.texture_manifest)
    o8_manifest = load_manifest(arguments.o8_manifest)
    if texture_manifest.store != store or o8_manifest.store != store:
        raise ValueError("ASSET_STORE_CONFIG_MANIFEST_MISMATCH")
    if arguments.offline_assets:
        if arguments.cache_root is None:
            raise ValueError("M8_OFFLINE_ASSET_CACHE_ROOT_REQUIRED")
        verify_materialized_manifest(manifest=texture_manifest, output_root=cache_root)
        verify_materialized_manifest(manifest=o8_manifest, output_root=cache_root)
    else:
        client = make_r2_client(R2Credentials(_env_file=credential_files(root)))
        fetch_manifest(client=client, manifest=texture_manifest, output_root=cache_root)
    texture_root = materialized_pack_root(
        output_root=cache_root, manifest=texture_manifest
    )
    texture_catalog = load_prepared_texture_catalog(
        texture_root / "prepared-texture-catalog.json"
    )
    if arguments.offline_assets:
        o8_root = materialized_pack_root(output_root=cache_root, manifest=o8_manifest)
        load_o8_asset_catalog(o8_root, profile=arguments.o8_profile)
    else:
        o8_root = materialize_o8_catalog(
            client=client,
            manifest=o8_manifest,
            output_root=cache_root,
            profile=arguments.o8_profile,
        )
    o7_root = arguments.o7_asset_root or cache_root / "m8-o7-imported-vegetation-v2"
    if not (o7_root / "o7-vegetation-catalog.json").is_file():
        prepare_o7_vegetation_catalog(arguments.o7_source_manifest, o7_root)
    return M8FinalSceneAssets(
        texture_catalog=texture_catalog,
        o7_asset_root=o7_root,
        o8_asset_root=o8_root,
    )
