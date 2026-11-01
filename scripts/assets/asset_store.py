"""Publish, verify, and explicitly fetch hash-locked simulation assets from R2."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path
from typing import Sequence

from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.infrastructure.assets.store import (
    AssetSourceFacts,
    R2Credentials,
    fetch_manifest,
    load_manifest,
    load_store_configuration,
    make_r2_client,
    publish_tree,
    verify_remote_manifest,
)


def repository_root(start: Path | None = None) -> Path:
    """Return the Git worktree or synchronized source-tree root."""
    candidate = (start or Path.cwd()).resolve()
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=candidate,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return Path(result.stdout.strip()).resolve()
    for path in (candidate, *candidate.parents):
        if (path / "pyproject.toml").is_file() and (path / "uv.lock").is_file():
            return path
    raise ValueError("ASSET_STORE_REPOSITORY_ROOT_NOT_FOUND")


def primary_checkout(root: Path) -> Path:
    """Return the checkout that owns the shared Git directory and local secrets."""
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return root
    return Path(result.stdout.strip()).resolve().parent


def credential_files(root: Path) -> tuple[Path, ...]:
    """Find ignored R2 dotenv files without copying them into feature worktrees."""
    candidates = (root / ".env.r2", primary_checkout(root) / ".env.r2")
    return tuple(dict.fromkeys(path for path in candidates if path.is_file()))


def write_manifest(path: Path, document: str) -> None:
    """Write one repeatable manifest after all kept uploads succeed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """Build the explicit asset-store argument parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--configuration",
        type=Path,
        default=Path("config/assets/r2-development-v1.json"),
    )
    parser.add_argument(
        "--logs-dir",
        type=Path,
        default=None,
        help="Defaults to the primary checkout's centralized development artifacts.",
    )
    commands = parser.add_subparsers(dest="actuator_command", required=True)

    publish = commands.add_parser("publish-tree")
    publish.add_argument("source_root", type=Path)
    publish.add_argument("manifest", type=Path)
    publish.add_argument("--logical-prefix", required=True)
    publish.add_argument("--asset-source", required=True)
    publish.add_argument("--asset-id", required=True)
    publish.add_argument("--license-id", required=True)
    publish.add_argument("--source-uri", required=True)
    publish.add_argument("--source-revision", required=True)
    publish.add_argument("--derivation-revision", required=True)

    publish_o8 = commands.add_parser("publish-o8-catalog")
    publish_o8.add_argument("catalog_root", type=Path)
    publish_o8.add_argument("manifest", type=Path)
    publish_o8.add_argument("--logical-root", required=True)
    publish_o8.add_argument("--profile", default="QUICK_SCENE_REVIEW")

    verify = commands.add_parser("verify")
    verify.add_argument("manifest", type=Path)

    fetch = commands.add_parser("fetch")
    fetch.add_argument("manifest", type=Path)
    fetch.add_argument("output_root", type=Path, nargs="?", default=None)

    fetch_o8 = commands.add_parser("fetch-o8-catalog")
    fetch_o8.add_argument("manifest", type=Path)
    fetch_o8.add_argument("output_root", type=Path, nargs="?", default=None)
    fetch_o8.add_argument("--profile", default="QUICK_SCENE_REVIEW")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one authenticated but non-interactive asset-store operation."""
    arguments = build_parser().parse_args(argv)
    root = repository_root()
    logs_dir = arguments.logs_dir or (
        primary_checkout(root) / "artifacts/development/asset-store"
    )
    configure_logging(logs_dir / "application.jsonl")
    credentials = R2Credentials(_env_file=credential_files(root))
    client = make_r2_client(credentials)
    configuration_path = arguments.configuration
    if not configuration_path.is_absolute():
        configuration_path = root / configuration_path
    store = load_store_configuration(configuration_path)

    if arguments.actuator_command == "publish-tree":
        source_facts = AssetSourceFacts(
            upstream_source=arguments.prediction_origin,
            asset_id=arguments.asset_id,
            license_id=arguments.license_id,
            source_uri=arguments.source_uri,
            source_revision=arguments.source_revision,
            derivation_revision=arguments.derivation_revision,
        )
        manifest = publish_tree(
            client=client,
            store=store,
            source_root=arguments.source_root,
            logical_prefix=arguments.logical_prefix,
            source_facts=source_facts,
        )
        write_manifest(
            arguments.manifest,
            manifest.model_dump_json(indent=2) + "\n",
        )
        print(f"published {len(manifest.objects)} objects, never overwritten")
        return 0
    if arguments.actuator_command == "publish-o8-catalog":
        from robot_cleaner.simulation.infrastructure.assets.distributed_catalog import (
            publish_o8_catalog,
        )
        from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
            O8CatalogProfile,
        )

        manifest = publish_o8_catalog(
            client=client,
            store=store,
            catalog_root=arguments.catalog_root,
            logical_root=arguments.logical_root,
            profile=O8CatalogProfile(arguments.profile),
        )
        write_manifest(
            arguments.manifest,
            manifest.model_dump_json(indent=2) + "\n",
        )
        print(
            f"published {len(manifest.objects)} O8 catalog objects, never overwritten"
        )
        return 0
    manifest = load_manifest(arguments.manifest)
    if manifest.store != store:
        raise ValueError("ASSET_STORE_CONFIGURATION_MANIFEST_MISMATCH")
    if arguments.actuator_command == "verify":
        verify_remote_manifest(client=client, manifest=manifest)
        print(f"verified {len(manifest.objects)} objects, never overwritten")
        return 0
    output_root = arguments.output_root or (
        primary_checkout(root) / "data/distributed-assets"
    )
    if arguments.actuator_command == "fetch-o8-catalog":
        from robot_cleaner.simulation.infrastructure.assets.distributed_catalog import (
            create_o8_catalog,
        )
        from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
            O8CatalogProfile,
        )

        catalog_root = create_o8_catalog(
            client=client,
            manifest=manifest,
            output_root=output_root,
            profile=O8CatalogProfile(arguments.profile),
        )
        print(f"wrote the O8 catalog to {catalog_root}")
        return 0
    fetched = fetch_manifest(
        client=client,
        manifest=manifest,
        output_root=output_root,
    )
    print(f"fetched {len(fetched)} objects, never overwritten")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
