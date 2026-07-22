"""O7 integrated vegetation geometry and task-semantics coverage."""

from robot_cleaner.scene.model.residential.environment import (
    InteractionRole,
    SceneObjectKind,
    SceneValidationReason,
    VegetationGeometry,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_plan import (
    compile_scene_access,
)
from robot_cleaner.simulation.environment.residential.generation.site.validation import (
    SceneValidator,
)


def test_o7_tree_members_are_distinct_grounded_runtime_meshes() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    members = {
        item.kind: item
        for item in scene.objects
        if item.semantic_id.startswith("tree.front.")
    }

    assert {
        SceneObjectKind.TREE_ROOT,
        SceneObjectKind.TREE_TRUNK,
        SceneObjectKind.TREE_BRANCH,
        SceneObjectKind.TREE_CANOPY,
    } <= set(members)
    for member in members.values():
        assert isinstance(member.geometry, VegetationGeometry)
        assert len(member.geometry.shared_geometry.vertices) > 8
    support_z_m = scene.terrain.height_at_m(
        members[SceneObjectKind.TREE_TRUNK].geometry.center_x_m,
        members[SceneObjectKind.TREE_TRUNK].geometry.center_y_m,
    )
    assert (
        abs(
            members[SceneObjectKind.TREE_ROOT].geometry.world_bounds.minimum.z_m
            - support_z_m
        )
        < 0.08
    )
    assert (
        members[SceneObjectKind.TREE_CANOPY].geometry.center_z_m
        > members[SceneObjectKind.TREE_TRUNK].geometry.center_z_m + 2.5
    )


def test_o7_windfall_branch_is_grounded_and_independently_movable() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    branch = next(
        item
        for item in scene.objects
        if item.semantic_id == "vegetation.windfall-branch"
    )
    support_z_m = scene.terrain.height_at_m(
        branch.geometry.center_x_m, branch.geometry.center_y_m
    )

    assert branch.kind is SceneObjectKind.TREE_BRANCH
    assert branch.interaction_role is InteractionRole.DYNAMIC_RIGID
    assert "windfall-branch" in branch.tags
    assert abs(branch.geometry.world_bounds.minimum.z_m - support_z_m) < 1.0e-6


def test_o7_root_envelope_changes_fixed_front_approach_position() -> None:
    scene = ResidentialSceneGenerator().generate(3, "dublin-raised-basement-terrace")
    without_roots = tuple(
        item for item in scene.objects if item.kind is not SceneObjectKind.TREE_ROOT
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
    _, without_root_approaches, _ = compile_scene_access(
        without_roots,
        scene.stay_region,
        scene.no_go_regions,
        tuple(first_surfaces),
        scene_seed=scene.seed,
        house_translation=scene.topology.house_translation,
        frontage_grade_deg=scene.terrain_profile.frontage_grade_deg,
        terrain_height_at=scene.terrain.height_at_m,
        require_heightfield_support=True,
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
        by_id[f"boundary.east.neighbour-hedge.{index}"] for index in (1, 2)
    )
    wall_cap = by_id["reference.boundary.low-wall.hedge-cap"]
    east_wall = by_id["boundary.east.wall"]
    low_wall = by_id["reference.boundary.low-wall"]
    side_hedge = by_id["reference.vegetation.hedge.side"]
    side_passage = by_id["access.side-passage"]
    side_passage_protrusion = by_id["access.side-passage.protrusion"]

    assert all(
        hedge.kind is SceneObjectKind.HEDGE
        and hedge.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and {"garden-fence", "neighbour-boundary"} <= set(hedge.tags)
        and hedge.parent_id == east_wall.semantic_id
        for hedge in neighbour_hedges
    )
    assert side_hedge.geometry.center_x_m == east_wall.geometry.center_x_m
    assert side_hedge.parent_id == east_wall.semantic_id
    assert {"garden-fence", "neighbour-boundary"} <= set(side_hedge.tags)
    assert (
        side_hedge.geometry.world_bounds.minimum.x_m
        - side_passage.geometry.world_bounds.minimum.x_m
        >= 1.8
    )
    assert all(
        hedge.geometry.world_bounds.minimum.x_m
        > side_passage_protrusion.geometry.world_bounds.maximum.x_m
        for hedge in neighbour_hedges
    )
    assert all(
        abs(
            hedge.geometry.world_bounds.minimum.z_m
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
            wall_cap.geometry.world_bounds.minimum.z_m
            - low_wall.geometry.world_bounds.maximum.z_m
        )
        < 0.02
    )


def test_o7_floating_tree_is_rejected_before_genesis() -> None:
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
