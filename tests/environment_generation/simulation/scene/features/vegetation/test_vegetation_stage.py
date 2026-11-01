"""O7 OpenUSD integration coverage for exact procedural vegetation meshes."""

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation import (
    export_o7_tree_openusd_stage,
    export_o7_vegetation_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import InteractionRole


def test_o7_stage_keeps_distinct_tree_members_and_visual_only_context(
    tmp_path: Path,
) -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")

    sidecar = export_o7_vegetation_openusd_stage(scene, tmp_path)

    openusd_stage_path = tmp_path / "o7-vegetation.usda"
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    entries = {entry.semantic_id: entry for entry in sidecar.entries}
    assert {
        "tree.front.root",
        "tree.front.trunk",
        "tree.front.branch.1",
        "tree.front.canopy",
        "tree.rear.root",
        "tree.rear.trunk",
        "tree.rear.canopy",
        "vegetation.context.east.tree.trunk",
        "vegetation.context.east.tree.canopy",
    } <= set(entries)
    assert (
        entries["vegetation.context.east.tree.trunk"].interaction_role
        is InteractionRole.KINEMATIC_VISUAL
    )
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    assert openusd_stage is not None
    root_mesh = UsdGeom.Mesh(
        openusd_stage.GetPrimAtPath(entries["tree.front.root"].geometry_prim_path)
    )
    trunk_mesh = UsdGeom.Mesh(
        openusd_stage.GetPrimAtPath(entries["tree.front.trunk"].geometry_prim_path)
    )
    assert len(root_mesh.GetPointsAttr().Get()) > 8
    assert root_mesh.GetPointsAttr().Get() != trunk_mesh.GetPointsAttr().Get()

    tree_openusd_stage_sidecar = export_o7_tree_openusd_stage(
        scene, tmp_path / "models"
    )
    assert {entry.semantic_id for entry in tree_openusd_stage_sidecar.entries} == {
        semantic_id for semantic_id in entries if semantic_id.startswith("tree.front.")
    }
