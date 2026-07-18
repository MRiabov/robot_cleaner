"""Curated Poly Haven acquisition-contract tests without network access."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8AssetFamily
from robot_cleaner.simulation.openusd.polyhaven_catalog import (
    PolyHavenAssetSelection,
    PolyHavenCatalogManifest,
    _validated_gltf_descriptor,
)

_MANIFEST = Path("config/procedural-environments/m8-o8-polyhaven-catalog-v1.json")


def test_polyhaven_manifest_pins_backyard_assets_without_transport_substitutes() -> (
    None
):
    manifest = PolyHavenCatalogManifest.model_validate_json(_MANIFEST.read_text())
    families = {asset.family for asset in manifest.assets}

    assert len(manifest.assets) == 11
    assert {
        O8AssetFamily.SHOVEL,
        O8AssetFamily.PATIO_TABLE,
        O8AssetFamily.PATIO_CHAIR,
        O8AssetFamily.HOSE_REEL,
        O8AssetFamily.WATERING_CAN,
        O8AssetFamily.PLANTER_POT,
        O8AssetFamily.GARDEN_GLOVES,
    } <= families
    assert not families & {
        O8AssetFamily.SEDAN,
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
