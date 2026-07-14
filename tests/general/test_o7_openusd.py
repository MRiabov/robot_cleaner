"""O7 imports actual prepared vegetation meshes into the integrated scene."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.openusd.o7 import export_o7_vegetation_stage
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o7_stage_replaces_tree_box_visuals_with_hash_bound_mesh_references(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o7_vegetation_stage(specification, tmp_path)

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
