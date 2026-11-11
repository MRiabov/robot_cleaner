from pathlib import Path

import pytest
import trimesh

from scripts.hardware.render_base_internal_layout import (
    build_analysis,
    export_glb,
    load_structure,
    scenario_summary,
    tank_geometric_capacity_l,
)

LAYOUT_PATH = Path(
    "docs/hardware/research/computation/base-internal-mass-layout/layout-v0.json"
)


@pytest.fixture
def scene_arrangement() -> dict[str, object]:
    return load_structure(LAYOUT_PATH)


def test_tank_and_battery_envelopes_meet_study_targets(
    scene_arrangement: dict[str, object],
) -> None:
    analysis = build_analysis(scene_arrangement)

    assert tank_geometric_capacity_l(scene_arrangement) == pytest.approx(10.0, abs=0.01)
    assert analysis["power"]["cartridge_count"] == 3
    assert analysis["power"]["per_cartridge_energy_wh"] == 256.0
    assert analysis["power"]["total_route_energy_wh"] == 768.0
    assert (
        analysis["power"]["total_route_energy_wh"]
        > analysis["power"]["required_route_energy_wh"]
    )
    assert analysis["power"]["cartridge_end_of_life_runtime_to_reserve_h"] >= 1.4
    assert analysis["power"]["route_end_of_life_runtime_to_reserve_h"] >= 4.0


@pytest.mark.parametrize("fill_fraction", [0.0, 0.5, 1.0])
def test_tank_fill_keeps_base_center_between_axles_and_near_centerline(
    scene_arrangement: dict[str, object], fill_fraction: float
) -> None:
    summary = scenario_summary(scene_arrangement, fill_fraction)
    center = summary["center_of_mass_m"]

    assert -0.27 < center[0] < 0.27
    assert abs(center[1]) < 0.005
    assert 0.0 < summary["front_axle_load_fraction"] < 1.0


def test_full_tank_moves_rear_biased_empty_base_to_balanced_axle_loads(
    scene_arrangement: dict[str, object],
) -> None:
    empty = scenario_summary(scene_arrangement, 0.0)
    full = scenario_summary(scene_arrangement, 1.0)

    assert empty["center_of_mass_m"][0] < 0.0
    assert abs(full["center_of_mass_m"][0]) < 0.04
    assert 0.5 < full["front_axle_load_fraction"] < 0.6
    assert full["front_axle_load_fraction"] > empty["front_axle_load_fraction"]


def test_invalid_tank_fraction_fails_closed(
    scene_arrangement: dict[str, object],
) -> None:
    with pytest.raises(ValueError, match="within"):
        scenario_summary(scene_arrangement, 1.01)


def test_battery_cartridge_clears_yaw_servo(
    scene_arrangement: dict[str, object],
) -> None:
    clearances = build_analysis(scene_arrangement)["clearances_m"]

    assert clearances["battery_cartridge_to_servo"] >= 0.01 - 1e-9


def test_rear_hose_route_clears_battery_drawer_and_rear_motor(
    scene_arrangement: dict[str, object],
) -> None:
    clearances = build_analysis(scene_arrangement)["clearances_m"]

    assert clearances["rear_hose_coupler_to_battery"] >= 0.02
    assert clearances["supply_line_to_rear_motor"] >= 0.015 - 1e-9


def test_glb_exports_named_packaging_components(
    scene_arrangement: dict[str, object], tmp_path: Path
) -> None:
    output = tmp_path / "layout.glb"

    export_glb(scene_arrangement, output)
    scene = trimesh.load(output, force="scene", process=False)

    assert isinstance(scene, trimesh.Scene)
    assert {
        "battery_cartridge",
        "tank_shell",
        "yaw_servo",
        "rear_hose_coupler",
        "external_supply_line",
    }.issubset(scene.graph.nodes_geometry)
