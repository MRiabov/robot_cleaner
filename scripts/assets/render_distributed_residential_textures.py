#!/usr/bin/env python3
"""Fetch the kept development PBR pack from R2 and render the M8 house."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    render_o2_house_structural,
)
from robot_cleaner.simulation.infrastructure.assets.store import (
    R2Credentials,
    fetch_manifest,
    load_manifest,
    load_store_configuration,
    make_r2_client,
    created_pack_root,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    load_prepared_texture_catalog,
)
from scripts.assets.asset_store import (
    credential_files,
    primary_checkout,
    repository_root,
)


def main() -> int:
    """Create the exact cached textures before Genesis starts."""
    parser = ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=202)
    parser.add_argument("--profile", default="dublin-raised-basement-terrace")
    parser.add_argument("--cache-root", type=Path)
    arguments = parser.parse_args()

    root = repository_root()
    primary = primary_checkout(root)
    configure_logging(primary / "artifacts/development/asset-store/application.jsonl")
    store = load_store_configuration(root / "config/assets/r2-development-v1.json")
    manifest = load_manifest(arguments.manifest)
    if manifest.store != store:
        raise ValueError("ASSET_STORE_CONFIGURATION_MANIFEST_MISMATCH")
    cache_root = arguments.cache_root or primary / "data/distributed-assets"
    client = make_r2_client(R2Credentials(_env_file=credential_files(root)))
    fetch_manifest(client=client, manifest=manifest, output_root=cache_root)
    pack_root = created_pack_root(
        output_root=cache_root,
        manifest=manifest,
    )
    catalog = load_prepared_texture_catalog(pack_root / "prepared-texture-catalog.json")
    result = render_o2_house_structural(
        arguments.seed,
        arguments.profile,
        arguments.output_dir,
        texture_catalog=catalog,
    )
    print(result)  # noqa: T201 - run output
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
