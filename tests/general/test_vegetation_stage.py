"""O7 imports actual prepared vegetation meshes into the integrated scene."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.assets import (
    RuntimeAssetRequest,
    prepare_runtime_asset,
    write_tiny_project_owned_runtime_fixture,
)
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage
from robot_cleaner.simulation.openusd.vegetation import (
    O7_ASSET_MANIFESTS,
    export_o7_vegetation_stage,
)


def test_o7_stage_replaces_tree_box_visuals_with_hash_bound_mesh_references(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    asset_root = _write_prepared_catalog(tmp_path / "asset-root")
    sidecar = export_o7_vegetation_stage(specification, tmp_path, asset_root=asset_root)

    validate_fixture_stage(tmp_path / "o7-vegetation.usda", sidecar)
    instances = [
        entry
        for entry in sidecar.entries
        if entry.semantic_id.startswith("vegetation.asset.")
    ]
    assert instances
    stage = Usd.Stage.Open(str(tmp_path / "o7-vegetation.usda"))
    assert stage
    for entry in instances:
        mesh = UsdGeom.Mesh(stage.GetPrimAtPath(entry.geometry_prim_path))
        assert mesh.GetPointsAttr().Get()
        assert entry.geometry_digest == stage.GetPrimAtPath(
            entry.prim_path
        ).GetCustomDataByKey("m8:runtime_glb_sha256")
        assert stage.GetPrimAtPath(f"{entry.prim_path}/Materials/default").IsValid()


def _write_prepared_catalog(root: Path) -> Path:
    source = root / "fixture-source.glb"
    source_sha256 = write_tiny_project_owned_runtime_fixture(source)
    for name, relative_manifest in O7_ASSET_MANIFESTS.items():
        manifest = root / relative_manifest
        prepared = prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id=f"fixture.{name}",
                source_glb=source,
                source_sha256=source_sha256,
                license_id="PROJECT-OWNED",
                source_uri="project://m8/o7-test-fixture",
                source_revision="fixture-v1",
                target_triangles=100,
                texture_max_px=512,
            ),
            manifest.parent,
        )
        manifest.write_text(prepared.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return root
