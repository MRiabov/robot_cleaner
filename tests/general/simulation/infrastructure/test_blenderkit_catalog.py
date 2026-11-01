from json import loads
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from robot_cleaner.simulation.infrastructure.openusd import blenderkit_catalog
from robot_cleaner.simulation.infrastructure.openusd.blenderkit_catalog import (
    BlenderKitAssetSelection,
    BlenderKitCatalogManifest,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
)

_MANIFEST = Path("config/procedural-environments/m8-o8-blenderkit-catalog-v1.json")


def test_blenderkit_manifest_pins_cc0_bicycle_source_without_credentials() -> None:
    content = _MANIFEST.read_text(encoding="utf-8")
    manifest = BlenderKitCatalogManifest.model_validate_json(content)

    assert [(asset.family, asset.file_type) for asset in manifest.assets] == [
        (O8AssetFamily.BICYCLE, "blend")
    ]
    assert all(asset.license_path_label == "cc_zero" for asset in manifest.assets)
    assert "BLENDKIT_API_KEY" not in content
    assert "filePath" not in content


def test_blenderkit_manifest_rejects_duplicate_family() -> None:
    selection = BlenderKitAssetSelection.model_validate(
        BlenderKitCatalogManifest.model_validate_json(
            _MANIFEST.read_text(encoding="utf-8")
        )
        .assets[0]
        .model_dump()
    )
    with pytest.raises(ValidationError, match="O8_BLENDERKIT_FAMILY_DUPLICATE"):
        BlenderKitCatalogManifest(
            schema_version=1,
            catalog_revision="duplicate",
            assets=(selection, selection),
        )


def test_blenderkit_descriptor_rejects_changed_upstream_pin() -> None:
    selection = BlenderKitCatalogManifest.model_validate_json(
        _MANIFEST.read_text(encoding="utf-8")
    ).assets[0]
    descriptor: dict[str, Any] = {
        "id": selection.asset_id,
        "assetBaseId": selection.asset_base_id,
        "license": "royalty_free",
        "author": {"fullName": selection.author_name},
        "files": [
            {
                "id": selection.file_id,
                "fileType": selection.file_type,
                "fileUploadSize": selection.file_size,
            }
        ],
    }

    with pytest.raises(ValueError, match="O8_BLENDERKIT_SOURCE_PIN_MISMATCH"):
        blenderkit_catalog._validate_asset_descriptor(selection, descriptor)


def test_blenderkit_preparation_requires_executable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def missing_executable(_name: str) -> None:
        return None

    monkeypatch.setattr(blenderkit_catalog, "which", missing_executable)

    with pytest.raises(RuntimeError, match="O8_BLENDER_EXECUTABLE_REQUIRED"):
        blenderkit_catalog.prepare_blenderkit_development_catalog(
            _MANIFEST,
            tmp_path,
            api_key=SecretStr("not-used"),
            blender_executable=str(tmp_path / "missing-blender"),
        )


def test_blenderkit_preparation_retains_review_sources_and_records_cache(
    tmp_path: Path,
) -> None:
    source_root = tmp_path / "temporary-source"
    source_root.mkdir()
    (source_root / "source.blend").write_bytes(b"source")
    review_root = blenderkit_catalog._retain_review_sources(
        source_root,
        tmp_path / "catalog" / "review-sources" / "blenderkit" / "v1",
    )
    manifest = BlenderKitCatalogManifest(
        schema_version=1,
        catalog_revision="v1",
        assets=(),
    )

    blenderkit_catalog._write_acquisition_lock(
        manifest, {}, (), tmp_path / "catalog", review_root
    )

    assert not source_root.exists()
    assert (review_root / "source.blend").read_bytes() == b"source"
    lock = loads(
        (tmp_path / "catalog" / "blenderkit-acquisition-lock.json").read_text()
    )
    assert lock["source_bundles_retained"] is True
    assert Path(lock["review_source_root"]) == review_root


def test_blenderkit_retained_source_rejects_changed_payload(tmp_path: Path) -> None:
    selection = BlenderKitCatalogManifest.model_validate_json(
        _MANIFEST.read_text(encoding="utf-8")
    ).assets[0]
    source = tmp_path / "bicycle.source.blend"
    source.write_bytes(b"changed")

    with pytest.raises(ValueError, match="O8_BLENDERKIT_RETAINED_SOURCE_HASH_MISMATCH"):
        blenderkit_catalog._verify_retained_source(selection, source)


def test_blenderkit_conversion_rejects_export_above_runtime_ceiling(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "source.blend"
    source.write_bytes(b"blend")
    target = tmp_path / "source.glb"

    def fake_run(*_args: object, **_kwargs: object) -> None:
        mesh = blenderkit_catalog.trimesh.creation.icosphere(subdivisions=2)
        blenderkit_catalog.trimesh.Scene(mesh).export(target)

    monkeypatch.setattr(blenderkit_catalog, "run", fake_run)

    with pytest.raises(ValueError, match="O8_BLENDERKIT_TRIANGLE_BUDGET_EXCEEDED"):
        blenderkit_catalog._convert_blend_to_glb(
            source,
            target,
            tmp_path / "blender",
            10,
            (1.0, 1.0, 1.0),
        )
