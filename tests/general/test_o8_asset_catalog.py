"""O8 catalog provenance, coverage and generic composition contracts."""

from hashlib import sha256
from pathlib import Path

import pytest
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.imported_assets import (
    export_o8_imported_assets_stage,
    load_o8_runtime_meshes,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8_PROJECT_ASSET_REVISION,
    O8AssetFamily,
    prepare_o8_asset_catalog,
)


def test_o8_catalog_covers_required_real_scale_project_owned_families(
    tmp_path: Path,
) -> None:
    catalog = prepare_o8_asset_catalog(tmp_path / "catalog")

    assert set(catalog) == set(O8AssetFamily)
    assert len(catalog) == 12
    for family, asset in catalog.items():
        prepared = asset.prepared
        assert prepared.license_id == "PROJECT-OWNED"
        assert prepared.source_uri == f"project://m8/o8/{family.value}"
        assert prepared.source_revision == O8_PROJECT_ASSET_REVISION
        assert prepared.units == "m"
        assert prepared.up_axis == "Y"
        assert prepared.triangle_count <= asset.specification.triangle_ceiling
        assert (
            max(
                component.base_colour_texture.width_px
                for component in prepared.components
            )
            <= asset.specification.texture_max_px
        )
        assert sha256(prepared.runtime_glb.read_bytes()).hexdigest() == (
            prepared.runtime_glb_sha256
        )
        assert sha256(prepared.usd_layer.read_bytes()).hexdigest() == (
            prepared.usd_layer_sha256
        )
        assert not {"kenney", "quaternius"} & set(
            prepared.source_uri.lower().split("/")
        )


def test_o8_integrated_stage_replaces_boxes_with_exact_catalog_glbs(
    tmp_path: Path,
) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    stage_dir = tmp_path / "stage"

    sidecar = export_o8_imported_assets_stage(scene, stage_dir)
    runtime_meshes = load_o8_runtime_meshes(stage_dir / "catalog")
    entries = {
        entry.semantic_id: entry
        for entry in sidecar.entries
        if entry.semantic_id.startswith("asset.")
    }

    assert set(entries) == {
        "asset.vehicle.customer",
        "asset.clutter.1",
        "asset.clutter.2",
        "asset.clutter.3",
        "asset.clutter.4",
    }
    stage = Usd.Stage.Open(str(stage_dir / "o8-imported-assets.usda"))
    assert stage is not None
    for entry in entries.values():
        assert UsdGeom.Mesh(stage.GetPrimAtPath(entry.geometry_prim_path))
        assert entry.geometry_digest in runtime_meshes
        root = stage.GetPrimAtPath(entry.prim_path)
        assert root.GetCustomDataByKey("m8:runtime_glb_sha256") == entry.geometry_digest
        assert root.GetCustomDataByKey("m8:license_id") == "PROJECT-OWNED"


def test_o8_unknown_family_fails_before_stage_materialization(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    index = next(
        index
        for index, item in enumerate(scene.objects)
        if item.semantic_id == "clutter.1"
    )
    item = scene.objects[index]
    invalid = scene.model_copy(
        update={
            "objects": (
                *scene.objects[:index],
                item.model_copy(update={"tags": ("asset-family:unknown",)}),
                *scene.objects[index + 1 :],
            )
        }
    )

    with pytest.raises(ValueError, match="O8_ASSET_FAMILY_UNKNOWN:clutter.1"):
        export_o8_imported_assets_stage(invalid, tmp_path / "stage")


def test_o8_dense_clutter_changes_obstacles_without_blocking_nominal_access() -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert by_id["clutter.1"].tags == ("hose", "asset-family:hose-reel")
    assert by_id["clutter.2"].kind.value == "BIN"
    assert by_id["clutter.2"].interaction_role.value == "DYNAMIC_RIGID"
    assert by_id["clutter.3"].kind.value == "BICYCLE"
    rear_route = next(
        route
        for route in scene.access_plan.routes
        if route.route_id == "route.rear.access"
    )
    assert rear_route.executable
    assert rear_route.minimum_clearance_m <= 0.10
