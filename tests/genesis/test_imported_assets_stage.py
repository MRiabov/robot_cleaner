"""O8 uses prepared mesh assets in the integrated O7 scene."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

import pytest
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    O8_ASSET_MANIFESTS,
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage
from robot_cleaner.simulation.openusd.vegetation import O7_ASSET_MANIFESTS


def test_o8_stage_composes_hash_bound_sedan_mesh_instead_of_vehicle_box(
    tmp_path: Path,
) -> None:
    asset_root = _write_catalog(tmp_path / "assets")
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o8_imported_assets_stage(
        specification, tmp_path / "stage", asset_root=asset_root
    )

    validate_fixture_stage(tmp_path / "stage" / "o8-imported-assets.usda", sidecar)
    sedan_entries = [
        entry
        for entry in sidecar.entries
        if entry.semantic_id.startswith("asset.vehicle.")
    ]
    assert sedan_entries
    stage = Usd.Stage.Open(str(tmp_path / "stage" / "o8-imported-assets.usda"))
    assert stage
    for entry in sedan_entries:
        assert (
            UsdGeom.Mesh(stage.GetPrimAtPath(entry.geometry_prim_path))
            .GetPointsAttr()
            .Get()
        )
        assert (
            stage.GetPrimAtPath(entry.prim_path).GetCustomDataByKey(
                "m8:runtime_glb_sha256"
            )
            == entry.geometry_digest
        )
        assert stage.GetPrimAtPath(entry.prim_path).GetCustomDataByKey("m8:asset_id")
        assert entry.geometry_digest in load_o8_runtime_meshes(asset_root)


@pytest.mark.genesis
@pytest.mark.genesis_qualification(
    reason="the assertion deliberately exercises raw referenced-USD scene construction"
)
def test_o8_referenced_assets_materialize_when_root_has_no_rotation_op(
    tmp_path: Path,
) -> None:
    asset_root = _write_catalog(tmp_path / "assets")
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )
    sidecar = export_o8_imported_assets_stage(
        specification, tmp_path / "stage", asset_root=asset_root
    )

    scene, mapping = build_usd_fixture_scene(
        tmp_path / "stage" / "o8-imported-assets.usda",
        sidecar,
        build=False,
        visual_only=True,
        runtime_meshes=load_o8_runtime_meshes(asset_root),
    )
    try:
        build_genesis_scene(scene)
        assert any(semantic_id.startswith("asset.vehicle.") for semantic_id in mapping)
    finally:
        scene.destroy()


def _write_catalog(root: Path) -> Path:
    source = root / "fixture.glb"
    source_sha256 = write_tiny_project_owned_runtime_fixture(source)
    for relative in (*O7_ASSET_MANIFESTS.values(), *O8_ASSET_MANIFESTS.values()):
        manifest = root / relative
        prepared = prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id="fixture."
                + manifest.stem.replace(".prepared", "").replace("_", "-"),
                source_glb=source,
                source_sha256=source_sha256,
                license_id="PROJECT-OWNED",
                source_uri="project://m8/o8-test-fixture",
                source_revision="fixture-v1",
                target_triangles=100,
                texture_max_px=512,
            ),
            manifest.parent,
        )
        manifest.write_text(prepared.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return root
