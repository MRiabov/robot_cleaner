#!/usr/bin/env python3
"""Materialize one immutable O8 catalog from R2 and render it without preparation."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.simulation.assets.distributed_catalog import materialize_o8_catalog
from robot_cleaner.simulation.assets.store import (
    R2Credentials,
    load_manifest,
    load_store_config,
    make_r2_client,
)
from robot_cleaner.simulation.genesis.environment.review.ordinary_assets import (
    render_o8_imported_development_assets,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from scripts.assets.asset_store import (
    credential_files,
    primary_checkout,
    repository_root,
)


def main() -> int:
    """Fetch the locked prepared closure, validate it, and render exact cached meshes."""
    parser = ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=202)
    parser.add_argument("--profile", default="rear-family-clutter")
    parser.add_argument(
        "--catalog-profile",
        choices=(
            O8CatalogProfile.QUICK_PIPELINE_REVIEW.value,
            O8CatalogProfile.M8_REVIEW.value,
        ),
        default=O8CatalogProfile.QUICK_PIPELINE_REVIEW.value,
    )
    parser.add_argument("--cache-root", type=Path)
    arguments = parser.parse_args()

    root = repository_root()
    primary = primary_checkout(root)
    configure_logging(primary / "artifacts/development/asset-store/application.jsonl")
    store = load_store_config(root / "config/assets/r2-development-v1.json")
    manifest = load_manifest(arguments.manifest)
    if manifest.store != store:
        raise ValueError("ASSET_STORE_CONFIG_MANIFEST_MISMATCH")
    client = make_r2_client(R2Credentials(_env_file=credential_files(root)))
    catalog_profile = O8CatalogProfile(arguments.catalog_profile)
    catalog_root = materialize_o8_catalog(
        client=client,
        manifest=manifest,
        output_root=arguments.cache_root or primary / "data/distributed-assets",
        profile=catalog_profile,
    )
    result = render_o8_imported_development_assets(
        arguments.seed,
        arguments.profile,
        arguments.output_dir,
        asset_root=catalog_root,
        catalog_profile=catalog_profile,
    )
    print(result)  # noqa: T201 - command result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
