"""O7 integrated vegetation geometry and task-semantics coverage."""

import pytest

from robot_cleaner.simulation.scene.features.backyard.access_plan import (
    compile_scene_access,
)
from robot_cleaner.simulation.scene.features.vegetation.models import VegetationGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.validation.models import (
    SceneValidationReason,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import InteractionRole, SceneObjectType


def test_o7_tree_members_are_distinct_grounded_runtime_meshes() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    members = {
        item.scene_object_type: item
        for item in scene.objects
        if item.semantic_id.startswith("tree.front.")
    }

    assert {
        SceneObjectType.TREE_ROOT,
        SceneObjectType.TREE_TRUNK,
        SceneObjectType.TREE_BRANCH,
        SceneObjectType.TREE_CANOPY,
    } <= set(members)
    for member in members.values():
        assert isinstance(member.geometry, VegetationGeometry)
        assert len(member.geometry.shared_geometry.vertices) > 8
    support_z_m = scene.terrain.height_at_m(
        members[SceneObjectType.TREE_TRUNK].geometry.center_x_m,
        members[SceneObjectType.TREE_TRUNK].geometry.center_y_m,
    )
    assert (
        abs(
            members[SceneObjectType.TREE_ROOT].geometry.world_frame_bounds.minimum.z_m
            - support_z_m
        )
        < 0.08
    )
    assert (
        members[SceneObjectType.TREE_CANOPY].geometry.center_z_m
        > members[SceneObjectType.TREE_TRUNK].geometry.center_z_m + 2.5
    )


def test_o7_root_envelope_changes_fixed_front_approach_position() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    without_roots = tuple(
        item
        for item in scene.objects
        if item.scene_object_type is not SceneObjectType.TREE_ROOT
    )
    first_surfaces = []
    window_ids: set[str] = set()
    for surface in scene.pane_surfaces:
        if (
            surface.approach_vector.y_m < -0.5
            and ".lower-ground" not in surface.window_id
            and surface.window_id not in window_ids
        ):
            first_surfaces.append(surface)
            window_ids.add(surface.window_id)
    assert scene.topology is not None
    _, without_root_approaches, _ = compile_scene_access(
        without_roots,
        scene.stay_region,
        scene.no_go_regions,
        tuple(first_surfaces),
        scene_seed=scene.seed,
        house_translation=scene.topology.house_translation,
        terrain_height_at=scene.terrain.height_at_m,
    )

    with_root = next(
        pose
        for pose in scene.approach_poses
        if pose.window_id == "house.window.front.right"
    )
    without_root = next(
        pose
        for pose in without_root_approaches
        if pose.window_id == "house.window.front.right"
    )
    assert with_root.position.x_m > without_root.position.x_m
    assert with_root.position.y_m < without_root.position.y_m


def test_o7_distant_vegetation_is_visual_only_and_reachable_members_are_not() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    distant = next(
        item
        for item in scene.objects
        if item.semantic_id == "vegetation.context.east.tree.trunk"
    )
    reachable = tuple(
        item for item in scene.objects if item.semantic_id.startswith("tree.front.")
    )

    assert distant.interaction_role is InteractionRole.KINEMATIC_VISUAL
    assert all(
        item.interaction_role is InteractionRole.STATIC_COLLIDABLE for item in reachable
    )


def test_o7_neighbour_boundaries_use_grounded_hedges_and_wall_caps() -> None:
    scene = ResidentialSceneGenerator().generate(3, "tralee-reference-12")
    by_id = {item.semantic_id: item for item in scene.objects}
    neighbour_hedges = tuple(
        by_id[f"job_site_edge.east.neighbour-hedge.{index}"] for index in (1, 2)
    )
    wall_cap = by_id["reference.job_site_edge.low-wall.hedge-cap"]
    east_wall = by_id["job_site_edge.east.wall"]
    low_wall = by_id["reference.job_site_edge.low-wall"]
    side_hedge = by_id["reference.vegetation.hedge.side"]
    side_passage = by_id["access.side-passage"]
    side_passage_protrusion = by_id["access.side-passage.protrusion"]

    assert all(
        hedge.scene_object_type is SceneObjectType.HEDGE
        and hedge.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and {"garden-fence", "neighbour-job_site_edge"} <= set(hedge.tags)
        and hedge.parent_id == east_wall.semantic_id
        for hedge in neighbour_hedges
    )
    assert side_hedge.geometry.center_x_m == east_wall.geometry.center_x_m
    assert side_hedge.parent_id == east_wall.semantic_id
    assert {"garden-fence", "neighbour-job_site_edge"} <= set(side_hedge.tags)
    assert (
        side_hedge.geometry.world_frame_bounds.minimum.x_m
        - side_passage.geometry.world_frame_bounds.minimum.x_m
        >= 1.8
    )
    assert all(
        hedge.geometry.world_frame_bounds.minimum.x_m
        > side_passage_protrusion.geometry.world_frame_bounds.maximum.x_m
        for hedge in neighbour_hedges
    )
    assert all(
        abs(
            hedge.geometry.world_frame_bounds.minimum.z_m
            - scene.terrain.height_at_m(
                hedge.geometry.center_x_m, hedge.geometry.center_y_m
            )
        )
        < 0.08
        for hedge in neighbour_hedges
    )
    assert wall_cap.parent_id == low_wall.semantic_id
    assert "wall-mounted" in wall_cap.tags
    assert (
        abs(
            wall_cap.geometry.world_frame_bounds.minimum.z_m
            - low_wall.geometry.world_frame_bounds.maximum.z_m
        )
        < 0.02
    )


def test_o7_floating_tree_is_rejected_before_backend() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    validator = SceneValidator()
    baseline = validator.validate(scene)
    assert validator.validate(scene) is baseline
    objects = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_z_m": item.geometry.center_z_m + 0.5}
                )
            }
        )
        if item.semantic_id == "tree.front.trunk"
        else item
        for item in scene.objects
    )

    report = validator.validate(scene.model_copy(update={"objects": objects}))

    assert not report.valid
    assert SceneValidationReason.INVALID_VEGETATION_ASSEMBLY in report.reasons


def test_o7_tree_roots_are_shallow_grounded_flares() -> None:
    """A tree root meets the ground as a flare, not a pedestal above it."""
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    roots = tuple(
        item
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.TREE_ROOT
    )

    assert roots
    for root in roots:
        bounds = root.geometry.world_frame_bounds
        support_z_m = scene.terrain.height_at_m(
            root.geometry.center_x_m, root.geometry.center_y_m
        )
        assert bounds.minimum.z_m == pytest.approx(support_z_m, abs=0.08)
        assert bounds.maximum.z_m - support_z_m <= 0.14
