from pathlib import Path

import pytest
import trimesh

from scripts.render_base_internal_layout import (
    build_analysis,
    export_glb,
    load_layout,
    scenario_summary,
    tank_geometric_capacity_l,
)

LAYOUT_PATH = Path("docs/research/hardware/base-internal-mass-layout/layout-v0.json")


@pytest.fixture
def layout() -> dict[str, object]:
    return load_layout(LAYOUT_PATH)


def test_tank_and_battery_envelopes_meet_study_targets(
    layout: dict[str, object],
) -> None:
    analysis = build_analysis(layout)

    assert tank_geometric_capacity_l(layout) == pytest.approx(10.0, abs=0.01)
    assert analysis["power"]["selected_nominal_energy_wh"] == 768.0
    assert (
        analysis["power"]["selected_nominal_energy_wh"]
        > analysis["power"]["required_nominal_energy_wh"]
    )
    assert analysis["power"]["end_of_life_runtime_to_reserve_h"] >= 4.0


@pytest.mark.parametrize("fill_fraction", [0.0, 0.5, 1.0])
def test_tank_fill_keeps_base_center_between_axles_and_near_centerline(
    layout: dict[str, object], fill_fraction: float
) -> None:
    summary = scenario_summary(layout, fill_fraction)
    center = summary["center_of_mass_m"]

    assert -0.27 < center[0] < 0.27
    assert abs(center[1]) < 0.001
    assert 0.0 < summary["front_axle_load_fraction"] < 1.0


def test_full_tank_corrects_permanent_rear_bias(layout: dict[str, object]) -> None:
    empty = scenario_summary(layout, 0.0)
    full = scenario_summary(layout, 1.0)

    assert empty["center_of_mass_m"][0] < 0.0
    assert abs(full["center_of_mass_m"][0]) < 0.01
    assert full["front_axle_load_fraction"] > empty["front_axle_load_fraction"]


def test_invalid_tank_fraction_fails_closed(layout: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="within"):
        scenario_summary(layout, 1.01)


def test_battery_modules_clear_yaw_servo(layout: dict[str, object]) -> None:
    clearances = build_analysis(layout)["clearances_m"]

    assert clearances["battery_left_to_servo"] >= 0.01 - 1e-9
    assert clearances["battery_right_to_servo"] >= 0.01 - 1e-9


def test_glb_exports_named_packaging_components(
    layout: dict[str, object], tmp_path: Path
) -> None:
    output = tmp_path / "layout.glb"

    export_glb(layout, output)
    scene = trimesh.load(output, force="scene", process=False)

    assert isinstance(scene, trimesh.Scene)
    assert {"battery_left", "battery_right", "tank_shell", "yaw_servo"}.issubset(
        scene.graph.nodes_geometry
    )
