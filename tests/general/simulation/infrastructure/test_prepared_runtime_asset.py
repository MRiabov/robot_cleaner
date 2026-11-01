"""Preparing a runtime asset must emit the renderable assets its manifest names."""

from hashlib import sha256
from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)


def test_prepare_emits_the_runtime_mesh_and_the_derived_usd_layer(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fixture-source.glb"
    write_tiny_project_owned_runtime_fixture(source)

    prepared = prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-lod",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="CC0-1.0",
            source_uri="project://m8/fixtures/textured-lod",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
            up_axis="Z",
        ),
        tmp_path / "prepared",
    )

    assert prepared.asset_id == "fixture.textured-lod"
    assert prepared.runtime_glb.is_file()
    assert prepared.usd_layer.is_file()
