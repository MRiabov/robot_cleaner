"""Actual Genesis render coverage for O2 structural mesh assembly."""

from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.domain.procedural_environment import SceneObject
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    O2_CI_COLLISION_SEMANTIC_IDS,
    house_camera_poses,
    render_o2_house_structural_review,
    render_o2_rigid_collision_review,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.geometry.terrain_proxy import (
    CI_TERRAIN_COLLISION_REPRESENTATION,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


def test_o2_structural_forms_share_the_materialized_terrain_datum() -> None:
    """Every reviewed foundation corner must meet its rendered height field."""
    for seed, profile_id in (
        (201, "dublin-reference-01"),
        (202, "dublin-reference-04"),
        (203, "dublin-reference-12"),
        (204, "tralee-reference-01"),
        (205, "tralee-reference-10"),
    ):
        specification = materialize_o1_runtime_specification(seed, profile_id)
        objects = {item.semantic_id: item for item in specification.objects}
        foundation = objects["house.foundation.plinth"].geometry.world_bounds
        for x_m in (foundation.minimum.x_m, foundation.maximum.x_m):
            for y_m in (foundation.minimum.y_m, foundation.maximum.y_m):
                assert specification.terrain.height_at_m(x_m, y_m) == pytest.approx(
                    foundation.minimum.z_m, abs=0.01
                )


def test_o2_facade_close_up_tracks_the_materialized_aperture_height() -> None:
    """Review framing must remain valid for translated single-storey forms."""
    specification = materialize_o1_runtime_specification(205, "tralee-reference-10")
    aperture_bounds = [
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id == "house.door.front"
        or item.semantic_id.startswith("house.window.front.")
    ]
    expected_center_z = (
        min(bounds.minimum.z_m for bounds in aperture_bounds)
        + max(bounds.maximum.z_m for bounds in aperture_bounds)
    ) / 2.0

    position, target, _up = house_camera_poses(specification)[
        "facade-aperture-close-up"
    ]

    assert position[2] == pytest.approx(expected_center_z)
    assert target[2] == pytest.approx(expected_center_z)


def test_o2_robot_view_stays_above_the_camera_location_terrain() -> None:
    specification = materialize_o1_runtime_specification(205, "tralee-reference-10")
    position, _target, _up = house_camera_poses(specification)["robot-height-front"]

    assert position[2] == pytest.approx(
        specification.terrain.height_at_m(position[0], position[1]) + 1.2
    )


def test_o2_extension_door_detail_tracks_the_complete_door_assembly() -> None:
    specification = materialize_o1_runtime_specification(205, "tralee-reference-10")
    door_bounds = [
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id.startswith("rear.extension.")
        and ".door." in item.semantic_id
    ]
    expected_center_x = (
        min(bounds.minimum.x_m for bounds in door_bounds)
        + max(bounds.maximum.x_m for bounds in door_bounds)
    ) / 2.0
    expected_center_z = (
        min(bounds.minimum.z_m for bounds in door_bounds)
        + max(bounds.maximum.z_m for bounds in door_bounds)
    ) / 2.0
    garden_edge_y = max(bounds.maximum.y_m for bounds in door_bounds)

    position, target, _up = house_camera_poses(specification)["extension-door-detail"]

    assert target == pytest.approx(
        (expected_center_x, garden_edge_y, expected_center_z)
    )
    assert position[0] > target[0]
    assert position[1] > target[1]


@pytest.mark.parametrize(
    ("seed", "profile_id"),
    (
        (202, "dublin-raised-basement-terrace"),
        (205, "tralee-reference-10"),
    ),
)
def test_o2_cleaning_head_view_selects_the_least_obscured_reachable_pane(
    seed: int, profile_id: str
) -> None:
    specification = materialize_o1_runtime_specification(seed, profile_id)
    panes = tuple(
        item
        for item in specification.objects
        if item.semantic_id.startswith("house.window.front.")
        and item.semantic_id.endswith(".pane")
        and item.reachable is True
    )
    curtain_rank = {"open": 1, "tied": 2, "partly-drawn": 3, "closed": 4}

    def rank(pane: SceneObject) -> int:
        opening_tag = f"opening:{pane.semantic_id.removesuffix('.pane')}"
        states = {
            tag.removeprefix("curtain-state:")
            for curtain in specification.objects
            if opening_tag in curtain.tags
            for tag in curtain.tags
            if tag.startswith("curtain-state:")
        }
        return min((curtain_rank[state] for state in states), default=0)

    position, target, _up = house_camera_poses(specification)[
        "cleaning-head-window-close-up"
    ]
    chosen = min(
        panes,
        key=lambda pane: abs(
            (
                pane.geometry.world_bounds.minimum.x_m
                + pane.geometry.world_bounds.maximum.x_m
            )
            / 2.0
            - target[0]
        ),
    )

    assert rank(chosen) == min(rank(pane) for pane in panes)
    assert chosen.geometry.world_bounds.minimum.y_m - position[1] >= 1.5


def test_o2_cleaning_head_view_falls_back_when_no_front_pane_is_reachable() -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace"
    )
    specification = specification.model_copy(
        update={
            "objects": tuple(
                item.model_copy(update={"reachable": False})
                if item.semantic_id.startswith("house.window.front.")
                and item.semantic_id.endswith(".pane")
                else item
                for item in specification.objects
            )
        }
    )

    position, target, _up = house_camera_poses(specification)[
        "cleaning-head-window-close-up"
    ]

    assert position[1] < target[1]


@pytest.mark.genesis_case("o2-visual")
def test_o2_runtime_render_contains_compiled_structural_house(tmp_path: Path) -> None:
    render_o2_house_structural_review(
        202,
        "dublin-raised-basement-terrace",
        tmp_path,
        resolution=(480, 360),
        view_ids=(
            "front",
            "rear",
            "perspective-north-east",
            "street-overview",
            "robot-height-front",
            "facade-aperture-close-up",
            "cleaning-head-window-close-up",
            "extension-join-close-up",
            "extension-door-detail",
        ),
    )
    image_path = tmp_path / "o2-house-structural.png"
    assert Image.open(image_path).size == (480, 360)
    mapping = loads((tmp_path / "o2-house-structural-mapping.json").read_text())
    assert "house.roof.west" in mapping
    manifest = loads((tmp_path / "o2-runtime-review-manifest.json").read_text())
    assert manifest["review_status"] == "PENDING_VISUAL_INSPECTION"
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "normal",
        "edge",
        "world-bounds",
    }
    assert manifest["render_materialization"] == {
        "entity_kind": "KINEMATIC_VISUAL",
        "collision_enabled": False,
        "reason": "camera review does not create physics evidence",
    }
    assert set(manifest["terrain_bound_material_region_ids"]) == {
        "site.road",
        "site.driveway.crossing",
        "terrain.driveway",
    }
    assert {
        manifest["runtime_mapping"][semantic_id]
        for semantic_id in manifest["terrain_bound_material_region_ids"]
    } == {"m8.native.terrain"}
    assert {
        "house.foundation.plinth",
        "house.main",
        "house.roof.west",
        "rear.extension",
        "rear.extension.roof",
    } <= set(manifest["compiled_world_bounds"])
    assert len(manifest["artifact_digests"]) == len(manifest["views"]) * 5 + 1
    assert {
        "street-overview",
        "robot-height-front",
        "facade-aperture-close-up",
        "cleaning-head-window-close-up",
        "extension-join-close-up",
        "extension-door-detail",
    } <= set(manifest["views"])
    interior = manifest["interior_background"]
    assert interior["entity_count"] > 0
    assert interior["interaction_role"] == "KINEMATIC_VISUAL"
    assert interior["changes_exterior_task_truth"] is False
    assert set(interior["runtime_entity_types"].values()) == {"KinematicEntity"}
    assert interior["rendered_triangle_count"] == interior["entity_count"] * 12
    assert manifest["performance"]["scene_build_and_first_step_ms"] > 0.0
    assert manifest["performance"]["all_camera_render_ms"] > 0.0
    assert manifest["performance"]["peak_rss_kib"] > 0
    for view_id in manifest["views"]:
        for pass_id in manifest["passes"]:
            assert (tmp_path / f"{view_id}-{pass_id}.png").is_file()


@pytest.mark.genesis_case("o2-collision")
def test_o2_rigid_collision_review_binds_structural_entities(tmp_path: Path) -> None:
    manifest_path = render_o2_rigid_collision_review(
        202, "dublin-raised-basement-terrace", tmp_path, resolution=(320, 240)
    )
    manifest = loads(manifest_path.read_text())

    assert manifest["collision_representation"] == "GENESIS_RIGID_ENTITY"
    assert manifest["collision_enabled"] is True
    assert "house.main" in manifest["rigid_collision_ids"]
    assert "house.window.front.left.pane" in manifest["rigid_collision_ids"]
    assert all(
        entity_type == "RigidEntity"
        for semantic_id, entity_type in manifest["runtime_entity_types"].items()
        if semantic_id in manifest["rigid_collision_ids"]
    )
    if manifest["ci_terrain_grid_size"] is not None:
        assert manifest["ci_collision_proxy"] == {
            "kind": "REPRESENTATIVE_SEMANTIC_SUBSET",
            "semantic_ids": sorted(O2_CI_COLLISION_SEMANTIC_IDS),
        }
        assert (
            manifest["ci_terrain_collision_proxy"]
            == CI_TERRAIN_COLLISION_REPRESENTATION
        )
        assert set(manifest["rigid_collision_ids"]) == O2_CI_COLLISION_SEMANTIC_IDS
