"""O3 OpenUSD export coverage for doors and base rectangular windows."""

from pathlib import Path

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.opening_assemblies import (
    export_o3_doors_windows_stage,
)
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o3_stage_contains_compiled_door_and_window_assemblies(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o3_doors_windows_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o3-doors-windows.usda", sidecar)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.door.front",
        "house.door.front.frame.west",
        "house.door.front.threshold",
        "house.door.front.glazing",
        "house.door.rear",
        "house.door.rear.frame.west",
        "house.door.rear.threshold",
        "house.door.side.east",
        "house.door.side.east.frame.east",
        "house.door.side.east.threshold",
        "house.window.front.left.pane",
        "house.window.front.left.pane.lower.right",
        "house.window.front.left.pane.upper.left",
        "house.window.front.left.pane.upper.right",
        "house.window.front.left.mullion.center",
        "house.window.front.left.transom.center",
        "house.window.front.left.reveal.west",
        "house.window.front.left.lintel",
    } <= semantic_ids


def test_o3_review_profile_contains_rectangular_bay_front_and_porch(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        701, "dublin-zero-setback-bay"
    )
    sidecar = export_o3_doors_windows_stage(specification, tmp_path)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}

    assert {
        "house.bay.front.pane",
        "house.bay.front.pane.east",
        "house.bay.front.frame.west",
        "house.bay.front.frame.east",
        "house.bay.front.sill",
        "house.bay.roof-cap",
        "house.bay.foundation",
        "house.porch.canopy",
        "house.porch.column.west",
        "house.porch.column.east",
    } <= semantic_ids
