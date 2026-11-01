"""O3 OpenUSD export coverage for doors and base rectangular windows."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.infrastructure.openusd.opening_assemblies import (
    export_o3_doors_windows_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.features.glazing.models import (
    PolygonPaneGeometry,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_o3_stage_contains_compiled_door_and_window_assemblies(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o3_doors_windows_openusd_stage(specification, tmp_path)

    validate_fixture_openusd_stage(tmp_path / "o3-doors-windows.usda", sidecar)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.door.front",
        "house.door.front.frame.west",
        "house.door.front.threshold",
        "house.door.front.glazing",
        "house.door.rear",
        "house.door.rear.frame.west",
        "house.door.rear.threshold",
        "house.entry.extension.door.lower-side",
        "house.window.front.left.pane",
        "house.window.front.left.pane.column.1",
        "house.window.front.left.mullion.center",
        "house.window.front.left.reveal.west",
        "house.window.front.left.lintel",
    } <= semantic_ids


def test_o3_review_profile_contains_integrated_bay_frames_and_porch(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(701, "dublin-zero-setback-bay")
    sidecar = export_o3_doors_windows_openusd_stage(specification, tmp_path)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}

    assert {
        "house.bay.front.pane",
        "house.bay.front.lower.frame.west",
        "house.bay.front.lower.frame.east",
        "house.bay.front.lower.frame.sill",
        "house.bay.side.west.pane",
        "house.bay.side.east.pane",
        "house.bay.foundation",
        "house.bay.roof",
        "house.porch.canopy",
        "house.porch.column.west",
        "house.porch.column.east",
    } <= semantic_ids
    by_id = {item.semantic_id: item for item in specification.objects}
    front_pane = by_id["house.bay.front.pane"].geometry
    assert isinstance(front_pane, (BoxGeometry, PolygonPaneGeometry))
    assert front_pane.yaw_deg == 0.0
    for side in ("west", "east"):
        side_pane = by_id[f"house.bay.side.{side}.pane"].geometry
        assert isinstance(side_pane, (BoxGeometry, PolygonPaneGeometry))
        assert abs(side_pane.yaw_deg) == pytest.approx(45.0)
