"""O3 OpenUSD export coverage for doors and base rectangular windows."""

from pathlib import Path

import pytest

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


def test_o3_review_profile_contains_rectangular_bay_front_and_porch(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(701, "dublin-zero-setback-bay")
    sidecar = export_o3_doors_windows_stage(specification, tmp_path)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}

    assert {
        "house.bay.front.pane",
        "house.bay.front.pane.east",
        "house.bay.front.frame.west",
        "house.bay.front.frame.east",
        "house.bay.front.sill",
        "house.bay.roof-cap",
        "house.bay.support-slab",
        "house.porch.canopy",
        "house.porch.column.west",
        "house.porch.column.east",
    } <= semantic_ids
    by_id = {item.semantic_id: item for item in specification.objects}
    support = by_id["house.bay.support-slab"].geometry
    roof_cap = by_id["house.bay.roof-cap"].geometry
    pane = by_id["house.bay.front.pane"].geometry
    front_facade = by_id["house.facade.front.band.0.pier.0"].geometry
    assert support.size_x_m == roof_cap.size_x_m == 2.25
    assert support.size_z_m == 0.12
    assert support.world_bounds.maximum.z_m == pytest.approx(
        pane.world_bounds.minimum.z_m
    )
    assert support.world_bounds.maximum.y_m == pytest.approx(
        front_facade.world_bounds.minimum.y_m
    )
    for side in ("west", "east"):
        side_pane = by_id[f"house.bay.side.{side}"].geometry
        rear_frame = by_id[f"house.bay.side.{side}.frame.rear"].geometry
        assert side_pane.yaw_deg == 0.0
        assert rear_frame.world_bounds.maximum.y_m == pytest.approx(
            front_facade.world_bounds.minimum.y_m
        )
