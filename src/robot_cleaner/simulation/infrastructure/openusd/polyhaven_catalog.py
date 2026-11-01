"""Explicit Poly Haven acquisition for the O8 imported development catalog."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

from __future__ import annotations

from hashlib import md5, sha256
from json import dumps, loads
from pathlib import Path
from shutil import move
from tempfile import mkdtemp
from typing import Any, Literal
from urllib.request import Request, urlopen

import trimesh
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
    O8CatalogAsset,
    O8ImportedAssetSource,
    prepare_o8_development_asset_catalog,
)

_API_ROOT = "https://api.polyhaven.com/files"
_CATALOG_REQUEST_CLIENT_LABEL = "robot-cleaner-m8-selective-acquisition/1"


class PolyHavenAssetSelection(BaseModel):
    """Pinned file inventory for one selectively acquired Poly Haven mesh."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    family: O8AssetFamily
    polyhaven_id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    source_node_name: str | None = Field(default=None, min_length=1)
    gltf_md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    include_md5: dict[str, str]

    @model_validator(mode="after")
    def validate_include_inventory(self) -> "PolyHavenAssetSelection":
        if not self.include_md5:
            raise ValueError("O8_POLYHAVEN_INCLUDE_INVENTORY_EMPTY")
        for relative_path, digest in self.include_md5.items():
            path = Path(relative_path)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("O8_POLYHAVEN_INCLUDE_PATH_UNSAFE")
            if len(digest) != 32 or any(
                character not in "0123456789abcdef" for character in digest
            ):
                raise ValueError("O8_POLYHAVEN_INCLUDE_MD5_INVALID")
        return self


class PolyHavenCatalogManifest(BaseModel):
    """Small curated source list; it is not a mirror of Poly Haven metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    catalog_revision: str = Field(min_length=1)
    source_resolution: Literal["1k"]
    assets: tuple[PolyHavenAssetSelection, ...]

    @model_validator(mode="after")
    def validate_unique_selections(self) -> "PolyHavenCatalogManifest":
        families = [asset.family for asset in self.assets]
        identifiers = [asset.polyhaven_id for asset in self.assets]
        if len(families) != len(set(families)):
            raise ValueError("O8_POLYHAVEN_FAMILY_DUPLICATE")
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("O8_POLYHAVEN_ASSET_DUPLICATE")
        return self


def prepare_polyhaven_development_catalog(
    manifest_path: Path, output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Fetch, verify and prepare imports while retaining review sources."""
    manifest = PolyHavenCatalogManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    source_root = Path(mkdtemp(prefix="m8-o8-polyhaven-"))
    retained_source_root = source_root
    try:
        sources, acquisition_records = _acquire_sources(manifest, source_root)
        catalog = prepare_o8_development_asset_catalog(sources, output_dir)
        review_source_root = _retain_review_sources(
            source_root,
            output_dir / "review-sources" / "polyhaven" / manifest.catalog_revision,
        )
        retained_source_root = review_source_root
        _write_acquisition_lock(
            manifest,
            catalog,
            acquisition_records,
            output_dir,
            review_source_root,
        )
    except BaseException as error:
        error.add_note(
            f"verified Poly Haven source workspace retained at {retained_source_root}"
        )
        raise
    return catalog


def prepare_polyhaven_retained_catalog(
    manifest_path: Path, retained_source_root: Path, output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Reprepare verified retained sources without downloading their payloads."""
    manifest = PolyHavenCatalogManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    sources, records = _load_retained_sources(manifest, retained_source_root)
    catalog = prepare_o8_development_asset_catalog(sources, output_dir)
    review_source_root = _retain_review_sources(
        retained_source_root,
        output_dir / "review-sources" / "polyhaven" / manifest.catalog_revision,
    )
    _write_acquisition_lock(manifest, catalog, records, output_dir, review_source_root)
    return catalog


def _retain_review_sources(source_root: Path, destination: Path) -> Path:
    if destination.exists():
        raise ValueError(f"O8_REVIEW_SOURCE_CACHE_EXISTS:{destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    return Path(move(str(source_root), destination))


def _acquire_sources(
    manifest: PolyHavenCatalogManifest, source_root: Path
) -> tuple[tuple[O8ImportedAssetSource, ...], tuple[dict[str, object], ...]]:
    sources: list[O8ImportedAssetSource] = []
    records: list[dict[str, object]] = []
    for selection in manifest.assets:
        descriptor = _api_descriptor(selection.polyhaven_id)
        gltf = _validated_gltf_descriptor(
            selection, manifest.source_resolution, descriptor
        )
        asset_root = source_root / selection.polyhaven_id
        gltf_path = asset_root / f"{selection.polyhaven_id}.gltf"
        _download_verified(gltf["url"], selection.gltf_md5, gltf_path)
        includes = gltf["include"]
        downloaded: list[dict[str, str]] = []
        for relative_path, expected_md5 in sorted(selection.include_md5.items()):
            entry = includes[relative_path]
            target = asset_root / relative_path
            _download_verified(entry["url"], expected_md5, target)
            downloaded.append(
                {"path": relative_path, "url": entry["url"], "md5": expected_md5}
            )
        source_glb = source_root / "assembled" / f"{selection.family.value}.glb"
        _assemble_glb(
            gltf_path, source_glb, source_node_name=selection.source_node_name
        )
        source_sha256 = _sha256(source_glb)
        sources.append(
            O8ImportedAssetSource(
                family=selection.family,
                source_glb=source_glb,
                source_sha256=source_sha256,
                source_uri=f"https://polyhaven.com/a/{selection.polyhaven_id}",
                source_revision=(
                    f"{manifest.catalog_revision}:{selection.polyhaven_id}:"
                    f"{selection.gltf_md5}"
                ),
                up_axis="Y",
            )
        )
        records.append(
            {
                "family": selection.family.value,
                "polyhaven_id": selection.polyhaven_id,
                "source_node_name": selection.source_node_name,
                "source_page": f"https://polyhaven.com/a/{selection.polyhaven_id}",
                "gltf_url": gltf["url"],
                "gltf_md5": selection.gltf_md5,
                "includes": downloaded,
                "assembled_source_sha256": source_sha256,
            }
        )
    return tuple(sources), tuple(records)


def _load_retained_sources(
    manifest: PolyHavenCatalogManifest, source_root: Path
) -> tuple[tuple[O8ImportedAssetSource, ...], tuple[dict[str, object], ...]]:
    """Validate a complete retained closure and reconstruct where it came from."""
    sources: list[O8ImportedAssetSource] = []
    records: list[dict[str, object]] = []
    for selection in manifest.assets:
        descriptor = _api_descriptor(selection.polyhaven_id)
        gltf = _validated_gltf_descriptor(
            selection, manifest.source_resolution, descriptor
        )
        asset_root = source_root / selection.polyhaven_id
        gltf_path = asset_root / f"{selection.polyhaven_id}.gltf"
        _verify_retained_file(gltf_path, selection.gltf_md5)
        downloaded: list[dict[str, str]] = []
        for relative_path, expected_md5 in sorted(selection.include_md5.items()):
            _verify_retained_file(asset_root / relative_path, expected_md5)
            downloaded.append(
                {
                    "path": relative_path,
                    "url": gltf["include"][relative_path]["url"],
                    "md5": expected_md5,
                }
            )
        source_glb = source_root / "assembled" / f"{selection.family.value}.glb"
        _assemble_glb(
            gltf_path, source_glb, source_node_name=selection.source_node_name
        )
        source_sha256 = _sha256(source_glb)
        sources.append(
            O8ImportedAssetSource(
                family=selection.family,
                source_glb=source_glb,
                source_sha256=source_sha256,
                source_uri=f"https://polyhaven.com/a/{selection.polyhaven_id}",
                source_revision=(
                    f"{manifest.catalog_revision}:{selection.polyhaven_id}:"
                    f"{selection.gltf_md5}"
                ),
                up_axis="Y",
            )
        )
        records.append(
            {
                "family": selection.family.value,
                "polyhaven_id": selection.polyhaven_id,
                "source_node_name": selection.source_node_name,
                "source_page": f"https://polyhaven.com/a/{selection.polyhaven_id}",
                "gltf_url": gltf["url"],
                "gltf_md5": selection.gltf_md5,
                "includes": downloaded,
                "assembled_source_sha256": source_sha256,
            }
        )
    return tuple(sources), tuple(records)


def _verify_retained_file(path: Path, expected_md5: str) -> None:
    if not path.is_file():
        raise ValueError(f"O8_POLYHAVEN_RETAINED_SOURCE_MISSING:{path.name}")
    digest = md5(path.read_bytes(), usedforsecurity=False).hexdigest()
    if digest != expected_md5:
        raise ValueError(f"O8_POLYHAVEN_RETAINED_SOURCE_HASH_MISMATCH:{path.name}")


def _api_descriptor(asset_id: str) -> dict[str, Any]:
    request = Request(
        f"{_API_ROOT}/{asset_id}", headers={"User-Agent": _CATALOG_REQUEST_CLIENT_LABEL}
    )
    with urlopen(request, timeout=60) as response:  # noqa: S310 - pinned HTTPS host
        document = loads(response.read())
    if not isinstance(document, dict):
        raise ValueError(f"O8_POLYHAVEN_API_INVALID:{asset_id}")
    return document


def _validated_gltf_descriptor(
    selection: PolyHavenAssetSelection,
    resolution: str,
    descriptor: dict[str, Any],
) -> dict[str, Any]:
    try:
        gltf = descriptor["gltf"][resolution]["gltf"]
        api_includes = gltf["include"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"O8_POLYHAVEN_GLTF_DESCRIPTOR_MISSING:{selection.polyhaven_id}"
        ) from error
    if gltf.get("md5") != selection.gltf_md5:
        raise ValueError(f"O8_POLYHAVEN_GLTF_PIN_MISMATCH:{selection.polyhaven_id}")
    if set(api_includes) != set(selection.include_md5) or any(
        api_includes[path].get("md5") != digest
        for path, digest in selection.include_md5.items()
    ):
        raise ValueError(f"O8_POLYHAVEN_INCLUDE_PIN_MISMATCH:{selection.polyhaven_id}")
    if not isinstance(gltf.get("url"), str) or not gltf["url"].startswith(
        "https://dl.polyhaven.org/"
    ):
        raise ValueError(f"O8_POLYHAVEN_DOWNLOAD_HOST_INVALID:{selection.polyhaven_id}")
    return gltf


def _download_verified(url: str, expected_md5: str, target: Path) -> None:
    if not url.startswith("https://dl.polyhaven.org/"):
        raise ValueError("O8_POLYHAVEN_DOWNLOAD_HOST_INVALID")
    request = Request(url, headers={"User-Agent": _CATALOG_REQUEST_CLIENT_LABEL})
    with urlopen(request, timeout=120) as response:  # noqa: S310 - validated HTTPS host
        content = response.read()
    if md5(content, usedforsecurity=False).hexdigest() != expected_md5:
        raise ValueError(f"O8_POLYHAVEN_DOWNLOAD_HASH_MISMATCH:{target.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _assemble_glb(
    gltf_path: Path, output_path: Path, *, source_node_name: str | None = None
) -> None:
    loaded = trimesh.load(gltf_path, force="scene", process=False)
    if not isinstance(loaded, trimesh.Scene) or not loaded.geometry:
        raise ValueError(f"O8_POLYHAVEN_SOURCE_GEOMETRY_MISSING:{gltf_path.stem}")
    if source_node_name is not None:
        if source_node_name not in loaded.graph.nodes_geometry:
            raise ValueError(
                f"O8_POLYHAVEN_SOURCE_NODE_MISSING:{gltf_path.stem}:{source_node_name}"
            )
        transform, geometry_name = loaded.graph[source_node_name]
        selected = loaded.geometry[geometry_name].copy()
        selected.apply_transform(transform)
        loaded = trimesh.Scene(selected)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    loaded.export(output_path, file_type="glb")


def _write_acquisition_lock(
    manifest: PolyHavenCatalogManifest,
    catalog: dict[O8AssetFamily, O8CatalogAsset],
    records: tuple[dict[str, object], ...],
    output_dir: Path,
    review_source_root: Path,
) -> None:
    imported = {
        family: asset
        for family, asset in catalog.items()
        if asset.prepared.license_id == "CC0-1.0"
    }
    document = {
        "schema_version": 1,
        "catalog_revision": manifest.catalog_revision,
        "source_bundles_retained": True,
        "review_source_root": str(review_source_root),
        "assets": [
            {
                **entry,
                "runtime_glb_sha256": imported[
                    O8AssetFamily(entry["family"])
                ].prepared.runtime_glb_sha256,
                "runtime_triangles": imported[
                    O8AssetFamily(entry["family"])
                ].prepared.triangle_count,
            }
            for entry in records
        ],
    }
    (output_dir / "polyhaven-acquisition-lock.json").write_text(
        dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
