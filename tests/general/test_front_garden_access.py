"""O5 front-garden geometry, ownership, and failure coverage."""

from __future__ import annotations

import pytest

from robot_cleaner.domain.procedural_environment import (
    SceneObjectKind,
    SceneValidationReason,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
    SceneValidator,
)


def test_o5_scene_contains_complete_recognizable_front_access_assemblies() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert {
        "garden.lawn.front",
        "garden.bed.edging.front",
        "garden.bed.edging.rear",
        "access.front-gate",
        "access.front-gate.post.1",
        "access.front-gate.handle",
        "access.front-gate.hinge-strap.1",
        "access.front-gate.frame.rail.middle",
        "access.driveway-gate.leaf.west",
        "access.driveway-gate.leaf.east",
        "access.driveway-gate.post.west",
        "access.side-gate",
        "access.side-gate.post.1",
        "access.side-gate.handle",
        "access.side-gate.fixed-panel",
        "access.side-gate.frame.stile.west",
        "access.entrance.landing",
        "access.entrance.railing.west.top",
        "garden.lightwell.floor",
        "garden.lightwell.grate.3",
        "garden.planter.front.west",
    } <= set(by_id)
    assert by_id["garden.lawn.front"].kind is SceneObjectKind.LAWN
    assert by_id["access.entrance.railing.west.top"].kind is SceneObjectKind.RAILING
    assert by_id["garden.lightwell.floor"].protected
    for gate_id in ("access.front-gate", "access.side-gate"):
        gate = by_id[gate_id].geometry.world_bounds
        handle = by_id[f"{gate_id}.handle"].geometry.world_bounds
        straps = (
            by_id[f"{gate_id}.hinge-strap.{index}"].geometry.world_bounds
            for index in (1, 2)
        )
        assert handle.minimum.z_m > gate.minimum.z_m + 0.20
        assert all(strap.minimum.z_m > gate.minimum.z_m + 0.20 for strap in straps)
    if by_id["boundary.front-wall"].kind is SceneObjectKind.WALL:
        assert "boundary.front-wall.coping" in by_id
    else:
        assert "boundary.front-wall.coping" not in by_id


def test_o5_gate_variants_keep_distinct_hinged_front_and_side_gates() -> None:
    scenes = tuple(
        ResidentialSceneGenerator().generate(
            seed, "dublin-mixed-lawn-drive-row", frontage_grade_deg=0.0
        )
        for seed in range(30)
    )
    signatures: set[tuple[str, float]] = set()
    for scene in scenes:
        assert scene.topology is not None
        by_id = {item.semantic_id: item for item in scene.objects}
        front_gate = by_id["access.front-gate"]
        side_gate = by_id["access.side-gate"]
        side_passage = by_id["access.side-passage"]
        signatures.add((scene.topology.gate_variant, front_gate.geometry.size_x_m))

        assert {"front-pedestrian-gate", "operable-hinged"} <= set(front_gate.tags)
        assert {"side-passage-gate", "operable-hinged"} <= set(side_gate.tags)
        assert front_gate.geometry.size_y_m == pytest.approx(0.12)
        assert side_gate.geometry.size_y_m == pytest.approx(0.12)
        assert side_passage.geometry.world_bounds.minimum.x_m <= (
            side_gate.geometry.world_bounds.minimum.x_m
        )
        assert side_gate.geometry.world_bounds.maximum.x_m <= (
            side_passage.geometry.world_bounds.maximum.x_m
        )
        driveway = by_id.get("terrain.driveway")
        if driveway is not None:
            assert not front_gate.geometry.overlaps_xy(driveway.geometry)

    assert {variant for variant, _ in signatures} == {"SIDE", "FRONT", "WIDE"}
    assert {width for _, width in signatures} == {0.95, 1.05, 1.1}


def test_o5_boundary_heights_vary_deterministically_within_physical_ranges() -> None:
    scenes = tuple(
        ResidentialSceneGenerator().generate(
            seed, "dublin-mixed-lawn-drive-row", frontage_grade_deg=0.0
        )
        for seed in range(30)
    )
    heights_by_variant: dict[str, set[float]] = {}
    side_heights: set[float] = set()
    ranges = {
        "LOW_WALL": (0.85, 1.20),
        "HEDGE": (1.25, 1.80),
        "MIXED": (1.10, 1.65),
    }
    for scene in scenes:
        assert scene.topology is not None
        by_id = {item.semantic_id: item for item in scene.objects}
        variant = scene.topology.boundary_variant
        height_m = by_id["boundary.front-wall"].geometry.size_z_m
        minimum_m, maximum_m = ranges[variant]
        assert minimum_m <= height_m <= maximum_m
        heights_by_variant.setdefault(variant, set()).add(height_m)
        side_heights.add(by_id["boundary.west.front-wall"].geometry.size_z_m)

    assert all(len(heights) > 1 for heights in heights_by_variant.values())
    assert len(side_heights) > 1
    assert all(1.45 <= height_m <= 1.90 for height_m in side_heights)


def test_o5_side_walls_are_continuous_and_extend_to_the_scene_datum() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    front = by_id["boundary.west.front-wall"].geometry.world_bounds
    rear = by_id["boundary.west.rear-wall"].geometry.world_bounds

    assert front.maximum.y_m == pytest.approx(rear.minimum.y_m)
    assert front.maximum.z_m == pytest.approx(rear.maximum.z_m)
    assert front.minimum.z_m <= 0.0
    assert rear.minimum.z_m <= 0.0


def test_o5_frontage_gates_and_boundaries_share_one_opening_plane() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    front_gate = by_id["access.front-gate"].geometry
    front_wall = by_id["boundary.front-wall"].geometry
    driveway_west = by_id["access.driveway-gate.leaf.west"].geometry
    driveway_east = by_id["access.driveway-gate.leaf.east"].geometry
    front_west_post = by_id["access.front-gate.post.1"].geometry.world_bounds
    front_east_post = by_id["access.front-gate.post.2"].geometry.world_bounds

    assert front_wall.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_west.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_east.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_east.world_bounds.maximum.x_m == pytest.approx(
        front_west_post.minimum.x_m
    )
    assert front_gate.world_bounds.minimum.x_m == pytest.approx(
        front_west_post.maximum.x_m
    )
    assert front_gate.world_bounds.maximum.x_m == pytest.approx(
        front_east_post.minimum.x_m
    )
    assert front_wall.world_bounds.minimum.x_m == pytest.approx(
        front_east_post.maximum.x_m
    )
    for leaf in (driveway_west, driveway_east):
        assert leaf.world_bounds.minimum.z_m == pytest.approx(
            front_gate.world_bounds.minimum.z_m
        )


def test_o5_vehicle_and_windows_clear_the_raised_entry_stair() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    vehicle = by_id["vehicle.customer"].geometry.world_bounds
    stair = by_id["house.entry.extension.tread.01"].geometry.world_bounds
    left_window = by_id["house.window.front.left.frame.bottom"].geometry.world_bounds
    right_window = by_id["house.window.front.right.frame.bottom"].geometry.world_bounds
    window_centres = (
        (left_window.minimum.x_m + left_window.maximum.x_m) / 2.0,
        (right_window.minimum.x_m + right_window.maximum.x_m) / 2.0,
    )
    house_centre_x_m = by_id["house.main"].geometry.center_x_m

    assert vehicle.maximum.x_m <= stair.minimum.x_m - 0.50
    assert len(window_centres) == 2
    assert abs(sum(window_centres) / 2.0 - house_centre_x_m) <= 0.35
    assert left_window.maximum.x_m < stair.minimum.x_m
    assert right_window.minimum.x_m > stair.maximum.x_m


def test_o5_full_bounds_validation_rejects_a_floating_out_of_region_planter() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    objects = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_x_m": item.geometry.center_x_m + 8.0}
                )
            }
        )
        if item.semantic_id == "garden.planter.front.west"
        else item
        for item in scene.objects
    )

    report = SceneValidator().validate(scene.model_copy(update={"objects": objects}))

    assert not report.valid
    assert SceneValidationReason.INVALID_GARDEN_PLACEMENT in report.reasons
    assert any(
        "garden.planter.front.west" in item.involved_ids for item in report.evidence
    )
