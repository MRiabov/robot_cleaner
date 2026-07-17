"""O3 rectangular window and entrance assembly invariants."""

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    SceneObjectKind,
    SceneValidationReason,
)
from robot_cleaner.domain.scene_geometry import Vec3
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
    SceneValidator,
    compile_o3_pane_surfaces,
    select_cleanable_panes,
)


def test_o3_front_window_partitions_opening_with_frames_members_and_cleanable_panes() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    prefix = "house.window.front.left"

    panes = [
        by_id[f"{prefix}.{suffix}"]
        for suffix in (
            "pane",
            "pane.lower.right",
            "pane.upper.left",
            "pane.upper.right",
        )
    ]
    assert all(pane.kind is SceneObjectKind.PANE for pane in panes)
    assert all("cleanable" in pane.tags for pane in panes)
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.bottom",
        f"{prefix}.frame.top",
        f"{prefix}.mullion.center",
        f"{prefix}.transom.center",
        f"{prefix}.reveal.west",
        f"{prefix}.reveal.east",
        f"{prefix}.lintel",
        f"{prefix}.sill",
    } <= set(by_id)
    assert len({pane.geometry.center_x_m for pane in panes}) == 2
    assert len({pane.geometry.center_z_m for pane in panes}) == 2


def test_o3_entrance_has_a_frame_threshold_and_non_target_glazing() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    prefix = "house.door.front"

    assert by_id[f"{prefix}.threshold"].kind is SceneObjectKind.STEP
    assert by_id[f"{prefix}.glazing"].kind is SceneObjectKind.PANE
    assert by_id[f"{prefix}.glazing"].reachable is False
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.top",
    } <= set(by_id)


def test_o3_rear_and_side_entrances_are_real_apertures_not_door_overlays() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    for prefix, facade, lateral_axis in (
        ("house.door.rear", "rear", "x"),
        ("house.door.side.east", "east", "y"),
    ):
        door = by_id[prefix]
        assert by_id[f"{prefix}.threshold"].kind is SceneObjectKind.STEP
        assert by_id[f"{prefix}.glazing"].kind is SceneObjectKind.PANE
        assert {
            f"{prefix}.frame.west",
            f"{prefix}.frame.east",
            f"{prefix}.frame.top",
        } <= set(by_id)
        facade_members = [
            item
            for item in scene.objects
            if item.kind is SceneObjectKind.FACADE and f"{facade}-facade" in item.tags
        ]
        assert facade_members
        for member in facade_members:
            member_bounds = member.geometry.world_bounds
            door_bounds = door.geometry.world_bounds
            if lateral_axis == "x":
                overlaps_opening = (
                    member_bounds.minimum.x_m < door_bounds.maximum.x_m
                    and door_bounds.minimum.x_m < member_bounds.maximum.x_m
                )
            else:
                overlaps_opening = (
                    member_bounds.minimum.y_m < door_bounds.maximum.y_m
                    and door_bounds.minimum.y_m < member_bounds.maximum.y_m
                )
            overlaps_height = (
                member_bounds.minimum.z_m < door_bounds.maximum.z_m
                and door_bounds.minimum.z_m < member_bounds.maximum.z_m
            )
            assert not (overlaps_opening and overlaps_height)


def test_o3_cleanable_pane_selection_ignores_hand_authored_reachability_flags() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    expected = tuple(
        item.semantic_id
        for item in select_cleanable_panes(scene.objects, scene.pane_surfaces)
    )
    changed = scene.model_copy(
        update={
            "objects": tuple(
                item.model_copy(update={"reachable": not bool(item.reachable)})
                if item.kind is SceneObjectKind.PANE
                else item
                for item in scene.objects
            )
        }
    )

    assert (
        tuple(
            item.semantic_id
            for item in select_cleanable_panes(
                changed.objects, changed.pane_surfaces
            )
        )
        == expected
    )
    assert SceneValidator().validate(changed).valid


def test_o3_pane_truth_owns_exact_site_geometry_and_two_window_approaches() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    surface = next(
        item
        for item in scene.pane_surfaces
        if item.pane_id == "house.window.front.left.pane"
    )
    pane = next(item for item in scene.objects if item.semantic_id == surface.pane_id)

    assert surface.window_id == "house.window.front.left"
    assert surface.facade_id == "house.facade.front"
    assert surface.boundary.transform.translation == Vec3(
        x_m=pane.geometry.center_x_m,
        y_m=pane.geometry.center_y_m,
        z_m=pane.geometry.center_z_m,
    )
    assert surface.boundary.transform.roll_deg == 90.0
    assert surface.boundary.outward_normal == Vec3(x_m=0.0, y_m=-1.0, z_m=0.0)
    assert surface.approach_vector == surface.boundary.outward_normal
    assert len(scene.task_truth.target_pane_ids) >= 4
    assert len({item.window_id for item in scene.pane_surfaces}) >= 2
    assert len({pose.window_id for pose in scene.approach_poses}) == 2


def test_o3_rejects_ownerless_or_reversed_pane_truth() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    first = scene.pane_surfaces[0]
    ownerless = first.model_copy(update={"window_id": "house.window.missing"})
    reversed_surface = first.model_copy(
        update={"approach_vector": Vec3(x_m=0.0, y_m=1.0, z_m=0.0)}
    )

    for changed_surface, reason in (
        (ownerless, SceneValidationReason.INVALID_PANE_OWNERSHIP),
        (reversed_surface, SceneValidationReason.INVALID_PANE_GEOMETRY),
    ):
        changed = scene.model_copy(
            update={"pane_surfaces": (changed_surface, *scene.pane_surfaces[1:])}
        )
        assert reason in SceneValidator().validate(changed).reasons


def test_o3_rejects_a_pane_partition_displaced_into_its_member_grid() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-12")
    pane_id = "house.window.front.centre-west.pane"
    displaced_objects = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_x_m": item.geometry.center_x_m + 0.02}
                )
            }
        )
        if item.semantic_id == pane_id
        else item
        for item in scene.objects
    )
    changed = scene.model_copy(
        update={
            "objects": displaced_objects,
            "pane_surfaces": compile_o3_pane_surfaces(displaced_objects),
        }
    )

    assert (
        SceneValidationReason.INCOMPLETE_PANE_PARTITION
        in SceneValidator().validate(changed).reasons
    )


def test_o3_front_threshold_anchor_is_owned_by_the_actual_door_assembly() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    assert scene.composition is not None
    door_anchor = next(
        anchor for anchor in scene.composition.anchors if anchor.anchor_id == "door"
    )
    door_connection = next(
        connection
        for connection in scene.composition.connections
        if connection.connection_id == "door-step"
    )

    assert door_anchor.owner_id == "house.door.front"
    assert door_connection.source_owner_id == "house.door.front"


def test_o3_rejects_a_door_displaced_back_into_its_structural_facade() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    rear_wall = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.facade.rear.band.0.pier.final"
    )
    displaced = tuple(
        item.model_copy(
            update={
                "geometry": BoxGeometry(
                    center_x_m=rear_wall.geometry.center_x_m,
                    center_y_m=rear_wall.geometry.center_y_m,
                    center_z_m=1.0,
                    size_x_m=1.0,
                    size_y_m=0.08,
                    size_z_m=2.0,
                )
            }
        )
        if item.semantic_id == "house.door.rear"
        else item
        for item in scene.objects
    )

    invalid = scene.model_copy(update={"objects": displaced})
    assert not SceneValidator().validate(invalid).valid
