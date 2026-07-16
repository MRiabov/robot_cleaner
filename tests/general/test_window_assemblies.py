"""O3 rectangular window and entrance assembly invariants."""

from robot_cleaner.domain.procedural_environment import BoxGeometry, SceneObjectKind
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
    SceneValidator,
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
    expected = tuple(item.semantic_id for item in select_cleanable_panes(scene.objects))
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
        tuple(item.semantic_id for item in select_cleanable_panes(changed.objects))
        == expected
    )
    assert SceneValidator().validate(changed).valid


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
