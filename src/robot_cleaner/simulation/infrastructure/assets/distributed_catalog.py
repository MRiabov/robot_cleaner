"""Portable R2 distribution for already-prepared runtime asset catalogs."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import urlparse

from robot_cleaner.simulation.infrastructure.assets.store import (
    AssetFileSource,
    AssetPackManifest,
    AssetSourceFacts,
    AssetStoreConfiguration,
    S3Client,
    created_pack_root,
    fetch_manifest,
    publish_files,
)
from robot_cleaner.simulation.infrastructure.openusd.assets import (
    PreparedRuntimeAsset,
    PreparedRuntimeComponent,
    PreparedTexture,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
    O8AssetPathBase,
    O8CatalogAsset,
    O8CatalogProfile,
    load_o8_asset_catalog,
)


def publish_o8_catalog(
    *,
    client: S3Client,
    store: AssetStoreConfiguration,
    catalog_root: Path,
    logical_root: str,
    profile: O8CatalogProfile,
) -> AssetPackManifest:
    """Publish one validated, portable O8 catalog without its retained sources."""
    catalog = load_o8_asset_catalog(catalog_root, profile=profile)
    root = PurePosixPath(logical_root).as_posix()
    sources: list[AssetFileSource] = []
    with TemporaryDirectory(prefix="robot-cleaner-o8-pack-") as directory:
        temporary_root = Path(directory)
        for family, asset in catalog.items():
            source_facts = _asset_source_facts(asset)
            portable = _portable_asset(asset, family)
            catalog_path = temporary_root / f"{family.value}.catalog.json"
            catalog_path.write_text(
                portable.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            sources.append(
                AssetFileSource(
                    source_path=catalog_path,
                    logical_path=f"{root}/{family.value}.catalog.json",
                    origin=source_facts,
                )
            )
            runtime_manifest = (
                temporary_root
                / family.value
                / (f"{portable.prepared.asset_id}.runtime.manifest.json")
            )
            runtime_manifest.parent.mkdir(parents=True)
            runtime_manifest.write_text(
                portable.prepared.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
            sources.append(
                AssetFileSource(
                    source_path=runtime_manifest,
                    logical_path=(
                        f"{root}/prepared/{family.value}/{runtime_manifest.name}"
                    ),
                    origin=source_facts,
                )
            )
            sources.extend(
                _runtime_sources(
                    root=root,
                    family=family,
                    prepared=asset.prepared,
                    source_facts=source_facts,
                )
            )
        return publish_files(
            client=client,
            store=store,
            logical_root=root,
            files=sources,
        )


def create_o8_catalog(
    *,
    client: S3Client,
    manifest: AssetPackManifest,
    output_root: Path,
    profile: O8CatalogProfile,
) -> Path:
    """Fetch and validate a prepared catalog; this path never runs preparation."""
    fetch_manifest(client=client, manifest=manifest, output_root=output_root)
    catalog_root = created_pack_root(output_root=output_root, manifest=manifest)
    load_o8_asset_catalog(catalog_root, profile=profile)
    return catalog_root


def _runtime_sources(
    *,
    root: str,
    family: O8AssetFamily,
    prepared: PreparedRuntimeAsset,
    source_facts: AssetSourceFacts,
) -> tuple[AssetFileSource, ...]:
    paths = {
        prepared.runtime_glb,
        prepared.usd_layer,
        *(
            component.base_colour_texture.texture_path
            for component in prepared.components
        ),
    }
    if not prepared.components:
        paths.add(prepared.base_colour_texture.texture_path)
    return tuple(
        AssetFileSource(
            source_path=path,
            logical_path=f"{root}/prepared/{family.value}/{path.name}",
            origin=source_facts,
        )
        for path in sorted(paths, key=lambda item: item.name)
    )


def _portable_asset(asset: O8CatalogAsset, family: O8AssetFamily) -> O8CatalogAsset:
    prepared = asset.prepared
    portable_textures = {
        texture.texture_path: _portable_texture(texture, family)
        for texture in (
            component.base_colour_texture for component in prepared.components
        )
    }
    base_texture = portable_textures.get(
        prepared.base_colour_texture.texture_path,
        _portable_texture(prepared.base_colour_texture, family),
    )
    components = tuple(
        _portable_component(component, family) for component in prepared.components
    )
    portable_prepared = prepared.model_copy(
        update={
            "runtime_glb": _portable_path(prepared.runtime_glb, family),
            "usd_layer": _portable_path(prepared.usd_layer, family),
            "base_colour_texture": base_texture,
            "components": components,
        }
    )
    return asset.model_copy(
        update={
            "prepared": portable_prepared,
            "path_base": O8AssetPathBase.CATALOG_ROOT,
        }
    )


def _portable_component(
    component: PreparedRuntimeComponent, family: O8AssetFamily
) -> PreparedRuntimeComponent:
    return component.model_copy(
        update={
            "base_colour_texture": _portable_texture(
                component.base_colour_texture, family
            )
        }
    )


def _portable_texture(
    texture: PreparedTexture, family: O8AssetFamily
) -> PreparedTexture:
    return texture.model_copy(
        update={"texture_path": _portable_path(texture.texture_path, family)}
    )


def _portable_path(path: Path, family: O8AssetFamily) -> Path:
    return Path("prepared") / family.value / path.name


def _asset_source_facts(asset: O8CatalogAsset) -> AssetSourceFacts:
    prepared = asset.prepared
    parsed = urlparse(prepared.source_uri)
    if parsed.scheme == "project":
        prediction_origin = "project"
        upstream_asset_id = prepared.asset_id
    elif parsed.netloc == "polyhaven.com":
        prediction_origin = "poly_haven"
        upstream_asset_id = parsed.path.rstrip("/").rsplit("/", maxsplit=1)[-1]
    elif parsed.netloc == "www.blenderkit.com":
        prediction_origin = "blenderkit"
        identifier = parsed.path.rstrip("/").rsplit("/", maxsplit=1)[-1]
        upstream_asset_id = f"asset-{identifier}"
    else:
        raise ValueError(f"O8_ASSET_PACK_PROVIDER_UNSUPPORTED:{prepared.asset_id}")
    return AssetSourceFacts(
        upstream_source=prediction_origin,
        asset_id=upstream_asset_id,
        license_id=prepared.license_id,
        source_uri=prepared.source_uri,
        source_revision=prepared.source_revision,
        derivation_revision=(
            f"{prepared.preparation_revision}:{prepared.catalog_revision}"
        ),
    )
