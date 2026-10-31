"""Curated Poly Haven acquisition-contract tests without network access."""

from json import loads
from pathlib import Path

import pytest
import trimesh
from pydantic import ValidationError

from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
)
from robot_cleaner.simulation.infrastructure.openusd.polyhaven_catalog import (
    PolyHavenAssetSelection,
    PolyHavenCatalogManifest,
    _assemble_glb,
    _retain_review_sources,
    _validated_gltf_descriptor,
    _verify_retained_file,
    _write_acquisition_lock,
)

_MANIFEST = Path("config/procedural-environments/m8-o8-polyhaven-catalog-v1.json")


def test_polyhaven_manifest_pins_backyard_assets_and_available_vehicle() -> None:
    manifest = PolyHavenCatalogManifest.model_validate_json(_MANIFEST.read_text())
    families = {asset.family for asset in manifest.assets}

    assert len(manifest.assets) == 12
    assert {
        O8AssetFamily.SEDAN,
        O8AssetFamily.SHOVEL,
        O8AssetFamily.PATIO_TABLE,
        O8AssetFamily.PATIO_CHAIR,
        O8AssetFamily.HOSE_REEL,
        O8AssetFamily.WATERING_CAN,
        O8AssetFamily.PLANTER_POT,
        O8AssetFamily.GARDEN_GLOVES,
    } <= families
    assert not families & {
        O8AssetFamily.VAN,
        O8AssetFamily.BICYCLE,
        O8AssetFamily.WHEELIE_BIN,
    }


def test_polyhaven_manifest_rejects_source_path_escape() -> None:
    with pytest.raises(ValidationError, match="O8_POLYHAVEN_INCLUDE_PATH_UNSAFE"):
        PolyHavenAssetSelection(
            family=O8AssetFamily.SHOVEL,
            polyhaven_id="example",
            gltf_md5="0" * 32,
            include_md5={"../source.bin": "1" * 32},
        )


def test_polyhaven_descriptor_rejects_changed_upstream_pin() -> None:
    selection = PolyHavenAssetSelection(
        family=O8AssetFamily.SHOVEL,
        polyhaven_id="example",
        gltf_md5="0" * 32,
        include_md5={"source.bin": "1" * 32},
    )
    descriptor = {
        "gltf": {
            "1k": {
                "gltf": {
                    "md5": "f" * 32,
                    "url": "https://dl.polyhaven.org/source.gltf",
                    "include": {"source.bin": {"md5": "1" * 32}},
                }
            }
        }
    }

    with pytest.raises(ValueError, match="O8_POLYHAVEN_GLTF_PIN_MISMATCH"):
        _validated_gltf_descriptor(selection, "1k", descriptor)


def test_polyhaven_preparation_retains_review_sources_and_records_cache(
    tmp_path: Path,
) -> None:
    source_root = tmp_path / "temporary-source"
    source_root.mkdir()
    (source_root / "source.glb").write_bytes(b"source")
    review_root = _retain_review_sources(
        source_root, tmp_path / "catalog" / "review-sources" / "polyhaven" / "v1"
    )
    manifest = PolyHavenCatalogManifest(
        schema_version=1,
        catalog_revision="v1",
        source_resolution="1k",
        assets=(),
    )

    _write_acquisition_lock(manifest, {}, (), tmp_path / "catalog", review_root)

    assert not source_root.exists()
    assert (review_root / "source.glb").read_bytes() == b"source"
    lock = loads((tmp_path / "catalog" / "polyhaven-acquisition-lock.json").read_text())
    assert lock["source_bundles_retained"] is True
    assert Path(lock["review_source_root"]) == review_root


def test_polyhaven_retained_source_rejects_changed_payload(tmp_path: Path) -> None:
    source = tmp_path / "source.gltf"
    source.write_bytes(b"changed")

    with pytest.raises(ValueError, match="O8_POLYHAVEN_RETAINED_SOURCE_HASH_MISMATCH"):
        _verify_retained_file(source, "0" * 32)


def test_polyhaven_assembly_selects_one_pinned_source_node(tmp_path: Path) -> None:
    source = trimesh.Scene()
    source.add_geometry(
        trimesh.creation.box(extents=(1.0, 1.0, 1.0)), node_name="chair"
    )
    source.add_geometry(
        trimesh.creation.box(extents=(2.0, 3.0, 4.0)), node_name="table"
    )
    source_path = tmp_path / "source.glb"
    source.export(source_path)
    output_path = tmp_path / "selected.glb"

    _assemble_glb(source_path, output_path, source_node_name="table")

    selected = trimesh.load(output_path, force="scene", process=False)
    assert isinstance(selected, trimesh.Scene)
    assert tuple(selected.extents) == pytest.approx((2.0, 3.0, 4.0))


def test_polyhaven_assembly_rejects_missing_pinned_source_node(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.glb"
    trimesh.Scene(trimesh.creation.box()).export(source_path)

    with pytest.raises(ValueError, match="O8_POLYHAVEN_SOURCE_NODE_MISSING"):
        _assemble_glb(source_path, tmp_path / "selected.glb", source_node_name="table")
