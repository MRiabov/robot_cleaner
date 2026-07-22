"""O8 uses prepared mesh assets in the integrated O7 scene."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

import pytest
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.imported_assets import (
    O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO,
    O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M,
    export_o8_catalog_stage,
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8AssetFamily,
    O8CatalogProfile,
    prepare_o8_local_fixture_catalog,
)
from robot_cleaner.simulation.openusd.stage import (
    stage_geometry_bounds,
    validate_fixture_stage,
)


def test_o8_stage_composes_hash_bound_ordinary_meshes_instead_of_boxes(
    tmp_path: Path,
) -> None:
    asset_root = _write_catalog(tmp_path / "assets")
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o8_imported_assets_stage(
        specification,
        tmp_path / "stage",
        asset_root=asset_root,
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
    )

    validate_fixture_stage(tmp_path / "stage" / "o8-imported-assets.usda", sidecar)
    asset_entries = [
        entry for entry in sidecar.entries if entry.semantic_id.startswith("asset.")
    ]
    assert {entry.semantic_id for entry in asset_entries} == {
        "asset.vehicle.customer",
        "asset.clutter.1",
        "asset.clutter.2",
        "asset.front.clutter.bicycle",
        "asset.front.clutter.planter-pot",
        "asset.front.clutter.watering-can",
        "asset.front.clutter.patio-chair",
    }
    stage = Usd.Stage.Open(str(tmp_path / "stage" / "o8-imported-assets.usda"))
    assert stage
    for entry in asset_entries:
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
        assert entry.geometry_digest in load_o8_runtime_meshes(
            asset_root, catalog_profile=O8CatalogProfile.CI_FIXTURE
        )
    bicycle = next(
        item
        for item in specification.objects
        if item.semantic_id == "front.clutter.bicycle"
    )
    bicycle_root = stage.GetPrimAtPath(
        next(
            entry.prim_path
            for entry in asset_entries
            if entry.semantic_id == "asset.front.clutter.bicycle"
        )
    )
    xform_values = {
        op.GetOpName().split(":")[-1]: op.Get()
        for op in UsdGeom.Xformable(bicycle_root).GetOrderedXformOps()
    }
    assert tuple(xform_values["rotateXYZ"]) == pytest.approx(
        (
            bicycle.geometry.roll_deg,
            bicycle.geometry.pitch_deg,
            bicycle.geometry.yaw_deg,
        )
    )


def test_o8_isolated_stage_applies_clearance_only_to_dynamic_families(
    tmp_path: Path,
) -> None:
    asset_root = _write_catalog(tmp_path / "assets")
    sidecar = export_o8_catalog_stage(
        tmp_path / "catalog-stage",
        asset_root=asset_root,
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
    )

    assert {entry.semantic_id for entry in sidecar.entries} == {
        f"catalog.{family.value}" for family in O8AssetFamily
    }
    bounds = stage_geometry_bounds(
        tmp_path / "catalog-stage" / "o8-asset-catalog.usda", sidecar
    )
    for entry in sidecar.entries:
        minimum, maximum = bounds[entry.semantic_id]
        height_m = maximum[2] - minimum[2]
        expected_clearance_m = (
            max(
                O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M,
                height_m * O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO,
            )
            if entry.interaction_role.value == "DYNAMIC_RIGID"
            else 0.0
        )
        assert minimum[2] == pytest.approx(expected_clearance_m)


@pytest.mark.genesis
@pytest.mark.genesis_qualification(
    reason="the assertion deliberately exercises raw referenced-USD scene construction"
)
def test_o8_referenced_assets_materialize_with_source_rotation(
    tmp_path: Path,
) -> None:
    asset_root = _write_catalog(tmp_path / "assets")
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )
    sidecar = export_o8_imported_assets_stage(
        specification,
        tmp_path / "stage",
        asset_root=asset_root,
        catalog_profile=O8CatalogProfile.CI_FIXTURE,
    )

    scene, mapping = build_usd_fixture_scene(
        tmp_path / "stage" / "o8-imported-assets.usda",
        sidecar,
        build=False,
        visual_only=True,
        runtime_meshes=load_o8_runtime_meshes(
            asset_root, catalog_profile=O8CatalogProfile.CI_FIXTURE
        ),
    )
    try:
        build_genesis_scene(scene)
        assert any(semantic_id.startswith("asset.vehicle.") for semantic_id in mapping)
    finally:
        scene.destroy()


def _write_catalog(root: Path) -> Path:
    prepare_o8_local_fixture_catalog(root)
    return root
