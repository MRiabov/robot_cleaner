"""Authenticated BlenderKit CC0 acquisition for gaps in the O8 catalog."""
# pyright: reportAny=false, reportUnknownMemberType=false

from __future__ import annotations

from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from shutil import move, which
from subprocess import CalledProcessError, run
from tempfile import mkdtemp
from typing import Any, Literal
from urllib.request import Request, urlopen
from uuid import getnode, uuid4

import trimesh
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8_ASSET_SPECS,
    O8AssetFamily,
    O8CatalogAsset,
    O8ImportedAssetSource,
    compose_o8_development_imports,
)

_API_ROOT = "https://www.blenderkit.com/api/v1"
_ASSET_HOST = "https://assets.blenderkit.com/"
_CLIENT_VERSION = "1.2.0"
_ADDON_VERSION = "3.13.0"
_CATALOG_REQUEST_CLIENT_LABEL = "robot-cleaner-m8-selective-acquisition/1"
_BLENDER_EXPORT_SCRIPT = (
    Path(__file__).resolve().parents[4] / "scripts" / "blender_export_glb.py"
)


class BlenderKitAssetSelection(BaseModel):
    """Pinned public metadata and source closure for one BlenderKit asset."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    family: O8AssetFamily
    asset_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    asset_base_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    file_id: int = Field(ge=1)
    file_type: Literal["resolution_0_5K", "blend"]
    file_size: int = Field(ge=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    author_name: str = Field(min_length=1)
    license_path_label: Literal["cc_zero"]
    decimation_scale_compensation: float = Field(ge=1.0, le=1.25)


class BlenderKitCatalogManifest(BaseModel):
    """Curated BlenderKit addition; credentials and signed URLs are never stored."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    catalog_revision: str = Field(min_length=1)
    assets: tuple[BlenderKitAssetSelection, ...]

    @model_validator(mode="after")
    def validate_unique_selections(self) -> "BlenderKitCatalogManifest":
        families = [asset.family for asset in self.assets]
        asset_ids = [asset.asset_id for asset in self.assets]
        if len(families) != len(set(families)):
            raise ValueError("O8_BLENDERKIT_FAMILY_DUPLICATE")
        if len(asset_ids) != len(set(asset_ids)):
            raise ValueError("O8_BLENDERKIT_ASSET_DUPLICATE")
        return self


def prepare_blenderkit_development_catalog(
    manifest_path: Path,
    output_dir: Path,
    *,
    api_key: SecretStr,
    blender_executable: str = "blender",
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Acquire, convert and prepare CC0 assets while retaining review sources."""
    blender_path, blender_version = _resolve_blender(blender_executable)
    manifest = BlenderKitCatalogManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    source_root = Path(mkdtemp(prefix="m8-o8-blenderkit-"))
    retained_source_root = source_root
    try:
        sources, records = _acquire_sources(
            manifest, source_root, api_key, blender_path, blender_version
        )
        catalog = compose_o8_development_imports(sources, output_dir)
        review_source_root = _retain_review_sources(
            source_root,
            output_dir / "review-sources" / "blenderkit" / manifest.catalog_revision,
        )
        retained_source_root = review_source_root
        _write_acquisition_lock(
            manifest, catalog, records, output_dir, review_source_root
        )
    except BaseException as error:
        error.add_note(
            f"verified BlenderKit source workspace retained at {retained_source_root}"
        )
        raise
    return catalog


def prepare_blenderkit_retained_catalog(
    manifest_path: Path,
    retained_source_root: Path,
    output_dir: Path,
    *,
    blender_executable: str = "blender",
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Reprepare a verified BlenderKit closure without downloading it again."""
    blender_path, blender_version = _resolve_blender(blender_executable)
    manifest = BlenderKitCatalogManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    sources, records = _load_retained_sources(
        manifest, retained_source_root, blender_path, blender_version
    )
    catalog = compose_o8_development_imports(sources, output_dir)
    review_source_root = _retain_review_sources(
        retained_source_root,
        output_dir / "review-sources" / "blenderkit" / manifest.catalog_revision,
    )
    _write_acquisition_lock(manifest, catalog, records, output_dir, review_source_root)
    return catalog


def _retain_review_sources(source_root: Path, destination: Path) -> Path:
    if destination.exists():
        raise ValueError(f"O8_REVIEW_SOURCE_CACHE_EXISTS:{destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    return Path(move(str(source_root), destination))


def _acquire_sources(
    manifest: BlenderKitCatalogManifest,
    source_root: Path,
    api_key: SecretStr,
    blender_path: Path,
    blender_version: str,
) -> tuple[tuple[O8ImportedAssetSource, ...], tuple[dict[str, object], ...]]:
    sources: list[O8ImportedAssetSource] = []
    records: list[dict[str, object]] = []
    for selection in manifest.assets:
        descriptor = _asset_descriptor(selection.asset_id)
        _validate_asset_descriptor(selection, descriptor)
        blend_path = source_root / f"{selection.family.value}.source.blend"
        _download_source(selection, blend_path, api_key)
        source_glb = source_root / f"{selection.family.value}.source.glb"
        _convert_blend_to_glb(
            blend_path,
            source_glb,
            blender_path,
            O8_ASSET_SPECS[selection.family].triangle_ceiling,
            tuple(
                value * selection.decimation_scale_compensation
                for value in O8_ASSET_SPECS[selection.family].size_m
            ),
        )
        glb_digest = _sha256(source_glb)
        sources.append(
            O8ImportedAssetSource(
                family=selection.family,
                source_glb=source_glb,
                source_sha256=glb_digest,
                source_uri=f"https://www.blenderkit.com/asset-gallery-detail/{selection.asset_id}/",
                source_revision=(
                    f"{manifest.catalog_revision}:{selection.asset_id}:"
                    f"{selection.file_id}:{selection.source_sha256}"
                ),
                up_axis="Y",
            )
        )
        records.append(_acquisition_note(selection, glb_digest, blender_version))
    return tuple(sources), tuple(records)


def _load_retained_sources(
    manifest: BlenderKitCatalogManifest,
    source_root: Path,
    blender_path: Path,
    blender_version: str,
) -> tuple[tuple[O8ImportedAssetSource, ...], tuple[dict[str, object], ...]]:
    sources: list[O8ImportedAssetSource] = []
    records: list[dict[str, object]] = []
    for selection in manifest.assets:
        descriptor = _asset_descriptor(selection.asset_id)
        _validate_asset_descriptor(selection, descriptor)
        blend_path = source_root / f"{selection.family.value}.source.blend"
        _verify_retained_source(selection, blend_path)
        source_glb = source_root / f"{selection.family.value}.source.glb"
        _convert_blend_to_glb(
            blend_path,
            source_glb,
            blender_path,
            O8_ASSET_SPECS[selection.family].triangle_ceiling,
            tuple(
                value * selection.decimation_scale_compensation
                for value in O8_ASSET_SPECS[selection.family].size_m
            ),
        )
        glb_digest = _sha256(source_glb)
        sources.append(
            O8ImportedAssetSource(
                family=selection.family,
                source_glb=source_glb,
                source_sha256=glb_digest,
                source_uri=(
                    "https://www.blenderkit.com/asset-gallery-detail/"
                    f"{selection.asset_id}/"
                ),
                source_revision=(
                    f"{manifest.catalog_revision}:{selection.asset_id}:"
                    f"{selection.file_id}:{selection.source_sha256}"
                ),
                up_axis="Y",
            )
        )
        records.append(_acquisition_note(selection, glb_digest, blender_version))
    return tuple(sources), tuple(records)


def _verify_retained_source(selection: BlenderKitAssetSelection, source: Path) -> None:
    if not source.is_file():
        raise ValueError("O8_BLENDERKIT_RETAINED_SOURCE_MISSING")
    if (
        source.stat().st_size != selection.file_size
        or _sha256(source) != selection.source_sha256
    ):
        raise ValueError("O8_BLENDERKIT_RETAINED_SOURCE_HASH_MISMATCH")


def _acquisition_note(
    selection: BlenderKitAssetSelection, glb_digest: str, blender_version: str
) -> dict[str, object]:
    return {
        "family": selection.family.value,
        "asset_id": selection.asset_id,
        "asset_base_id": selection.asset_base_id,
        "asset_page": (
            f"https://www.blenderkit.com/asset-gallery-detail/{selection.asset_id}/"
        ),
        "author_name": selection.author_name,
        "license": "CC0-1.0",
        "file_id": selection.file_id,
        "file_type": selection.file_type,
        "file_size": selection.file_size,
        "source_blend_sha256": selection.source_sha256,
        "converted_source_glb_sha256": glb_digest,
        "blender_version": blender_version,
        "decimation_scale_compensation": selection.decimation_scale_compensation,
    }


def _resolve_blender(executable: str) -> tuple[Path, str]:
    resolved = which(executable)
    if resolved is None:
        candidate = Path(executable).expanduser()
        if not candidate.is_file():
            raise RuntimeError(
                "O8_BLENDER_EXECUTABLE_REQUIRED: install Blender or pass "
                "`blender=<path>` to the preparation recipe"
            )
        resolved = str(candidate.resolve())
    try:
        result = run(  # noqa: S603 - executable is explicitly resolved above
            [resolved, "--version"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (CalledProcessError, OSError) as error:
        raise RuntimeError("O8_BLENDER_EXECUTABLE_INVALID") from error
    version = result.stdout.splitlines()[0].strip() if result.stdout else ""
    if not version.startswith("Blender "):
        raise RuntimeError("O8_BLENDER_VERSION_INVALID")
    return Path(resolved), version


def _asset_descriptor(asset_id: str) -> dict[str, Any]:
    request = Request(
        f"{_API_ROOT}/assets/{asset_id}/",
        headers={"User-Agent": _CATALOG_REQUEST_CLIENT_LABEL},
    )
    with urlopen(request, timeout=60) as response:  # noqa: S310 - fixed HTTPS host
        document = loads(response.read())
    if not isinstance(document, dict):
        raise ValueError(f"O8_BLENDERKIT_API_INVALID:{asset_id}")
    return document


def _validate_asset_descriptor(
    selection: BlenderKitAssetSelection, descriptor: dict[str, Any]
) -> None:
    author = descriptor.get("author")
    files = descriptor.get("files")
    file_entry = (
        next(
            (
                entry
                for entry in files
                if isinstance(entry, dict) and entry.get("id") == selection.file_id
            ),
            None,
        )
        if isinstance(files, list)
        else None
    )
    valid = (
        descriptor.get("id") == selection.asset_id
        and descriptor.get("assetBaseId") == selection.asset_base_id
        and descriptor.get("license") == selection.license_path_label
        and isinstance(author, dict)
        and author.get("fullName") == selection.author_name
        and isinstance(file_entry, dict)
        and file_entry.get("fileType") == selection.file_type
        and file_entry.get("fileUploadSize") == selection.file_size
    )
    if not valid:
        raise ValueError(f"O8_BLENDERKIT_SOURCE_PIN_MISMATCH:{selection.family.value}")


def _download_source(
    selection: BlenderKitAssetSelection, target: Path, api_key: SecretStr
) -> None:
    headers = _client_headers()
    headers["Authorization"] = f"Bearer {api_key.get_secret_value()}"
    request = Request(
        f"{_API_ROOT}/downloads/{selection.file_id}/?scene_uuid={uuid4()}",
        headers=headers,
    )
    with urlopen(request, timeout=60) as response:  # noqa: S310 - fixed HTTPS host
        descriptor = loads(response.read())
    url = descriptor.get("filePath") if isinstance(descriptor, dict) else None
    if not isinstance(url, str) or not url.startswith(_ASSET_HOST):
        raise ValueError("O8_BLENDERKIT_DOWNLOAD_HOST_INVALID")
    download_headers = _client_headers()
    download_headers["Cookie"] = "allow_compression=true"
    with urlopen(  # noqa: S310 - signed URL host validated above
        Request(url, headers=download_headers), timeout=120
    ) as response:
        content = response.read()
    if (
        len(content) != selection.file_size
        or sha256(content).hexdigest() != selection.source_sha256
    ):
        raise ValueError(
            f"O8_BLENDERKIT_DOWNLOAD_HASH_MISMATCH:{selection.family.value}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _client_headers() -> dict[str, str]:
    return {
        "Platform-Version": "linux",
        "System-ID": f"{getnode():015d}",
        "Addon-Version": _ADDON_VERSION,
        "Client-Version": _CLIENT_VERSION,
        "User-Agent": _CATALOG_REQUEST_CLIENT_LABEL,
    }


def _convert_blend_to_glb(
    source: Path,
    target: Path,
    blender_path: Path,
    triangle_ceiling: int,
    target_size_m: tuple[float, float, float],
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        run(  # noqa: S603 - executable was resolved and validated before acquisition
            [
                str(blender_path),
                "--background",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(_BLENDER_EXPORT_SCRIPT),
                "--",
                str(source.resolve()),
                str(target.resolve()),
                str(triangle_ceiling),
                *(str(value) for value in target_size_m),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )
    except (CalledProcessError, OSError) as error:
        raise RuntimeError(f"O8_BLENDER_CONVERSION_FAILED:{source.stem}") from error
    loaded = trimesh.load(target, force="scene", process=False)
    if not isinstance(loaded, trimesh.Scene) or not loaded.geometry:
        raise ValueError(f"O8_BLENDERKIT_CONVERTED_GEOMETRY_MISSING:{source.stem}")
    if sum(len(mesh.faces) for mesh in loaded.geometry.values()) > triangle_ceiling:
        raise ValueError(f"O8_BLENDERKIT_TRIANGLE_BUDGET_EXCEEDED:{source.stem}")


def _write_acquisition_lock(
    manifest: BlenderKitCatalogManifest,
    catalog: dict[O8AssetFamily, O8CatalogAsset],
    records: tuple[dict[str, object], ...],
    output_dir: Path,
    review_source_root: Path,
) -> None:
    document = {
        "schema_version": 1,
        "catalog_revision": manifest.catalog_revision,
        "credentials_retained": False,
        "signed_urls_retained": False,
        "source_bundles_retained": True,
        "review_source_root": str(review_source_root),
        "assets": [
            {
                **entry,
                "runtime_glb_sha256": catalog[
                    O8AssetFamily(entry["family"])
                ].prepared.runtime_glb_sha256,
                "runtime_triangles": catalog[
                    O8AssetFamily(entry["family"])
                ].prepared.triangle_count,
            }
            for entry in records
        ],
    }
    (output_dir / "blenderkit-acquisition-lock.json").write_text(
        dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
