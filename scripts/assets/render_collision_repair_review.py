#!/usr/bin/env python3
"""Render unchanged O8 visuals beside their watertight collision passes."""

from __future__ import annotations

from argparse import ArgumentParser
from json import dumps
from pathlib import Path

from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.simulation.assets.distributed_catalog import materialize_o8_catalog
from robot_cleaner.simulation.assets.store import (
    R2Credentials,
    load_manifest,
    load_store_config,
    make_r2_client,
)
from robot_cleaner.simulation.genesis.environment.assets.review import (
    render_prepared_runtime_asset_review,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8_ASSET_SPECS,
    O8AssetFamily,
    O8CatalogProfile,
    load_o8_asset_catalog,
)
from scripts.assets.asset_store import (
    credential_files,
    primary_checkout,
    repository_root,
)


def main() -> int:
    """Materialize the locked assets and render the two observed warning cases."""
    parser = ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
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
    catalog_root = materialize_o8_catalog(
        client=client,
        manifest=manifest,
        output_root=arguments.cache_root or primary / "data/distributed-assets",
        profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW,
    )
    catalog = load_o8_asset_catalog(
        catalog_root, profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW
    )
    outputs = {}
    for family in (O8AssetFamily.HOSE_REEL, O8AssetFamily.SEDAN):
        outputs[family.value] = str(
            render_prepared_runtime_asset_review(
                catalog[family].prepared,
                arguments.output_dir / family.value,
                collision_triangle_ceiling=O8_ASSET_SPECS[family].triangle_ceiling,
            )
        )
    print(dumps(outputs, indent=2, sort_keys=True))  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
