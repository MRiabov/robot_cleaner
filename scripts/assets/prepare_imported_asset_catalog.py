#!/usr/bin/env python3
"""Prepare the mixed-provider O8 development catalog and review source cache."""

from argparse import ArgumentParser
from gc import collect
from hashlib import sha256
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from robot_cleaner.simulation.infrastructure.openusd.blenderkit_catalog import (
    prepare_blenderkit_development_overlay,
    prepare_blenderkit_retained_overlay,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetOrigin,
    O8CatalogAsset,
)
from robot_cleaner.simulation.infrastructure.openusd.polyhaven_catalog import (
    PolyHavenCatalogManifest,
    prepare_polyhaven_development_catalog,
    prepare_polyhaven_retained_catalog,
)


class _AcquisitionSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    blendkit_api_key: SecretStr


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument(
        "--polyhaven-manifest",
        type=Path,
        default=Path("config/procedural-environments/m8-o8-polyhaven-catalog-v1.json"),
    )
    parser.add_argument(
        "--blenderkit-manifest",
        type=Path,
        default=Path("config/procedural-environments/m8-o8-blenderkit-catalog-v1.json"),
    )
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--polyhaven-review-source-root", type=Path)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--blenderkit-review-source-root", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-8/o8-imported-catalog"),
    )
    args = parser.parse_args()
    settings = _AcquisitionSettings(_env_file=args.env_file)
    if not _prepared_polyhaven_base_is_current(
        args.polyhaven_manifest, args.output_dir
    ):
        if args.polyhaven_review_source_root is None:
            prepare_polyhaven_development_catalog(
                args.polyhaven_manifest, args.output_dir
            )
        else:
            prepare_polyhaven_retained_catalog(
                args.polyhaven_manifest,
                args.polyhaven_review_source_root,
                args.output_dir,
            )
    # Poly Haven preparation may release large Trimesh scenes and source textures
    # only when cyclic collection runs. Reclaim that provider phase before Blender
    # starts so the combined command does not retain both working sets.
    collect()
    if args.blenderkit_review_source_root is None:
        catalog = prepare_blenderkit_development_overlay(
            args.blenderkit_manifest,
            args.output_dir,
            api_key=settings.blendkit_api_key,
            blender_executable=args.blender,
        )
    else:
        catalog = prepare_blenderkit_retained_overlay(
            args.blenderkit_manifest,
            args.blenderkit_review_source_root,
            args.output_dir,
            blender_executable=args.blender,
        )
    imported_count = sum(
        asset.origin is O8AssetOrigin.IMPORTED_CC0 for asset in catalog.values()
    )
    fixture_count = len(catalog) - imported_count
    print(  # noqa: T201 - preparation command result
        f"prepared {imported_count} imported and {fixture_count} local-fixture "
        f"families in {args.output_dir}"
    )


def _prepared_polyhaven_base_is_current(manifest_path: Path, output_dir: Path) -> bool:
    lock_path = output_dir / "polyhaven-acquisition-lock.json"
    if not lock_path.is_file():
        return False
    manifest = PolyHavenCatalogManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    for selection in manifest.assets:
        entry_path = output_dir / f"{selection.family.value}.catalog.json"
        if not entry_path.is_file():
            return False
        asset = O8CatalogAsset.model_validate_json(
            entry_path.read_text(encoding="utf-8")
        )
        prepared = asset.prepared
        if (
            asset.origin is not O8AssetOrigin.IMPORTED_CC0
            or not prepared.runtime_glb.is_file()
            or sha256(prepared.runtime_glb.read_bytes()).hexdigest()
            != prepared.runtime_glb_sha256
            or not prepared.usd_layer.is_file()
            or sha256(prepared.usd_layer.read_bytes()).hexdigest()
            != prepared.usd_layer_sha256
        ):
            return False
    return True


if __name__ == "__main__":
    main()
