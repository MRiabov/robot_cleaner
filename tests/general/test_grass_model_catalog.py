"""Pinned imported-model contract for M8 visible lawn grass."""

from pathlib import Path

from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_CATALOG_REVISION,
    load_grass_model_selection,
)

_MANIFEST = Path("config/procedural-environments/m8-polyhaven-grass-model-v1.json")


def test_grass_model_catalog_pins_real_polyhaven_geometry_and_textures() -> None:
    selection = load_grass_model_selection(_MANIFEST)

    assert selection.catalog_revision == GRASS_MODEL_CATALOG_REVISION
    assert selection.polyhaven_id == "grass_medium_01"
    assert selection.license_id == "CC0-1.0"
    assert selection.authors == ("Rico Cilliers", "Rob Tuytel")
    assert selection.gltf_md5 == "28dd8247f3faa749bf87a0b84be01e7e"
    assert "grass_medium_01.bin" in selection.include_md5
    assert selection.alpha_md5 == "6b5b251ef1ca9a69ab9f49def66d758a"
    assert any(name.endswith("_small_a_LOD0") for name in selection.source_node_names)
    assert any(name.endswith("_large_a_LOD0") for name in selection.source_node_names)
    assert selection.tile_tuft_count == 225
    assert selection.target_triangles == 40_000
