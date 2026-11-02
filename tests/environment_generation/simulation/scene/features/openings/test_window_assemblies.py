"""O3 rectangular window and entrance assembly invariants."""

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.features.openings.panes import (
    compile_o3_pane_surfaces,
)
from robot_cleaner.simulation.scene.features.openings.window_grid import (
    rectangular_window_grid,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.validation.models import (
    SceneValidationReason,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
    select_cleanable_panes,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType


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
            "pane.column.1",
        )
    ]
    assert all(pane.scene_object_type is SceneObjectType.PANE for pane in panes)
    assert all("cleanable" in pane.tags for pane in panes)
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.bottom",
        f"{prefix}.frame.top",
        f"{prefix}.mullion.center",
        f"{prefix}.reveal.west",
        f"{prefix}.reveal.east",
        f"{prefix}.lintel",
        f"{prefix}.sill",
    } <= set(by_id)
    assert len({pane.geometry.center_x_m for pane in panes}) == 2
    assert len({pane.geometry.center_z_m for pane in panes}) == 1
    assert panes[0].geometry.size_x_m / panes[1].geometry.size_x_m == pytest.approx(
        0.68 / 0.32
    )
    assert not any(identifier.startswith(f"{prefix}.transom.") for identifier in by_id)
    outer_center_x_m = (
        by_id[f"{prefix}.frame.west"].geometry.center_x_m
        + by_id[f"{prefix}.frame.east"].geometry.center_x_m
    ) / 2.0
    assert by_id[f"{prefix}.mullion.center"].geometry.center_x_m > outer_center_x_m


def test_o3_unequal_vertical_split_mirrors_the_narrow_opening_light() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    left = "house.window.front.left"
    right = "house.window.front.right"

    assert (
        by_id[f"{left}.pane"].geometry.size_x_m
        > by_id[f"{left}.pane.column.1"].geometry.size_x_m
    )
    assert (
        by_id[f"{right}.pane"].geometry.size_x_m
        < by_id[f"{right}.pane.column.1"].geometry.size_x_m
    )
    assert "unequal-vertical-narrow-east" in by_id[f"{left}.pane"].tags
    assert "unequal-vertical-narrow-west" in by_id[f"{right}.pane"].tags


def test_o3_projecting_sills_span_the_complete_recess_depth() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    front_frame = by_id[
        "house.window.front.left.frame.bottom"
    ].geometry.world_frame_bounds
    front_sill = by_id["house.window.front.left.sill"].geometry.world_frame_bounds
    side_frame = by_id[
        "house.window.side.east.front.frame.bottom"
    ].geometry.world_frame_bounds
    side_sill = by_id["house.window.side.east.front.sill"].geometry.world_frame_bounds

    assert front_frame.minimum.y_m - front_sill.minimum.y_m >= 0.16
    assert front_sill.maximum.y_m - front_frame.maximum.y_m >= 0.16
    assert side_frame.minimum.x_m - side_sill.minimum.x_m >= 0.16
    assert side_sill.maximum.x_m - side_frame.maximum.x_m >= 0.16
    assert by_id["house.window.front.left.sill"].geometry.size_z_m == pytest.approx(
        0.16
    )
    assert all(
        item.geometry.size_y_m == pytest.approx(0.30)
        for item in scene.objects
        if item.semantic_id.startswith("house.elevation.front.wall-band.")
    )


def test_o3_reference_portfolio_contains_multiple_rectangular_topologies() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    topology_tags = {
        tag
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
        for tag in item.tags
    }

    assert {
        "unequal-vertical-narrow-east",
        "unequal-vertical-narrow-west",
        "picture-with-sidelights",
        "three-light",
        "four-light",
        "sash-two-part",
        "toplight-over-pair",
        "three-row",
    } <= topology_tags


def test_weighted_rectangular_grid_supports_arbitrary_bounded_column_ratios() -> None:
    grid = rectangular_window_grid(
        2.4,
        1.5,
        column_weights=(0.2, 0.5, 0.3),
        row_weights=(1.0,),
        mullion_width_m=0.075,
        transom_height_m=0.075,
    )

    assert len(grid.cells) == 3
    assert len(grid.mullions) == 2
    assert not grid.transoms
    assert sum(cell.width_m for cell in grid.cells) + 0.15 == pytest.approx(2.4)
    assert tuple(cell.width_m for cell in grid.cells) == pytest.approx(
        tuple(2.25 * weight for weight in (0.2, 0.5, 0.3))
    )


def test_weighted_rectangular_grid_rejects_non_positive_weights() -> None:
    with pytest.raises(ValueError, match="O3_WINDOW_GRID_WEIGHTS_INVALID"):
        rectangular_window_grid(
            2.4,
            1.5,
            column_weights=(1.0, 0.0),
            row_weights=(1.0,),
            mullion_width_m=0.075,
            transom_height_m=0.075,
        )


def test_o3_entrance_has_a_frame_threshold_and_non_target_glazing() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    prefix = "house.door.front"

    assert by_id[f"{prefix}.threshold"].scene_object_type is SceneObjectType.STEP
    assert by_id[f"{prefix}.glazing"].scene_object_type is SceneObjectType.PANE
    assert by_id[f"{prefix}.glazing"].reachable is False
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.top",
    } <= set(by_id)


def test_o3_rear_and_side_entrances_are_real_apertures_not_door_overlays() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-zero-setback-bay")
    by_id = {item.semantic_id: item for item in scene.objects}

    for prefix, elevation, lateral_axis in (
        ("house.door.rear", "rear", "x"),
        ("house.door.side.east", "east", "y"),
    ):
        door = by_id[prefix]
        assert by_id[f"{prefix}.threshold"].scene_object_type is SceneObjectType.STEP
        assert by_id[f"{prefix}.glazing"].scene_object_type is SceneObjectType.PANE
        assert {
            f"{prefix}.frame.west",
            f"{prefix}.frame.east",
            f"{prefix}.frame.top",
        } <= set(by_id)
        elevation_members = [
            item
            for item in scene.objects
            if item.scene_object_type is SceneObjectType.ELEVATION_WALL
            and f"{elevation}-elevation" in item.tags
        ]
        assert elevation_members
        for member in elevation_members:
            member_bounds = member.geometry.world_frame_bounds
            door_bounds = door.geometry.world_frame_bounds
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
                if item.scene_object_type is SceneObjectType.PANE
                else item
                for item in scene.objects
            )
        }
    )

    assert (
        tuple(
            item.semantic_id
            for item in select_cleanable_panes(changed.objects, changed.pane_surfaces)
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
    assert surface.elevation_id == "house.elevation.front"
    assert surface.pane_surface_outline.transform.translation == Vec3(
        x_m=pane.geometry.center_x_m,
        y_m=pane.geometry.center_y_m,
        z_m=pane.geometry.center_z_m,
    )
    assert surface.pane_surface_outline.transform.roll_deg == 90.0
    assert surface.pane_surface_outline.outward_normal == Vec3(
        x_m=0.0, y_m=-1.0, z_m=0.0
    )
    assert surface.approach_vector == surface.pane_surface_outline.outward_normal
    assert len(scene.job_specification.target_pane_ids) >= 4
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
        if item.semantic_id == "house.elevation.rear.wall-band.0.pier.final"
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


def _depth_axis(item: SceneObject) -> str:
    """Return the wall-normal axis of a thin pane, which is the axis it seats on."""
    geometry = item.geometry
    assert isinstance(geometry, BoxGeometry)
    return "x" if geometry.size_x_m < geometry.size_y_m else "y"


def _depth_interval(item: SceneObject, axis: str) -> tuple[float, float]:
    bounds = item.geometry.world_frame_bounds
    return (
        getattr(bounds.minimum, f"{axis}_m"),
        getattr(bounds.maximum, f"{axis}_m"),
    )


def test_o3_window_glass_is_seated_inside_the_frame_depth() -> None:
    """A pane behind the frame leaves a slot around the glass at every corner."""
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    for prefix in (
        "house.window.front.left",
        "house.window.side.east.front",
    ):
        pane = by_id[f"{prefix}.pane"]
        axis = _depth_axis(pane)
        frame_minimum, frame_maximum = _depth_interval(
            by_id[f"{prefix}.frame.west"], axis
        )
        pane_minimum, pane_maximum = _depth_interval(pane, axis)

        assert frame_minimum < pane_minimum < pane_maximum < frame_maximum


def test_o3_door_glazing_is_held_by_the_opening_panel_plane() -> None:
    """Glazing ahead of the opening panel reads as a window in front of the door."""
    scene = ResidentialSceneGenerator().generate(202, "dublin-zero-setback-bay")
    by_id = {item.semantic_id: item for item in scene.objects}

    for prefix in (
        "house.door.front",
        "house.door.rear",
        "house.door.side.east",
    ):
        glazing = by_id[f"{prefix}.glazing"]
        axis = _depth_axis(glazing)
        stile_minimum, stile_maximum = _depth_interval(
            by_id[f"{prefix}.opening-panel.stile.west"], axis
        )
        glazing_minimum, glazing_maximum = _depth_interval(glazing, axis)

        assert stile_minimum < glazing_minimum < glazing_maximum < stile_maximum


def test_o3_rear_windows_stay_clear_of_the_attached_extension_walls() -> None:
    """A rear aperture laid out across the whole wall can land inside a side wall."""
    for seed, profile_id in (
        (1944685605, "tralee-multi-glazed-bungalow"),
        (101, "dublin-reference-12"),
        (801, "dublin-raised-basement-terrace"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        by_id = {item.semantic_id: item for item in scene.objects}
        walls = [
            item
            for item in scene.objects
            if "rear-extension" in item.tags and "structural-wall" in item.tags
        ]
        members = [
            item
            for item in scene.objects
            if item.semantic_id.startswith(("house.window.rear", "house.door.rear"))
        ]

        assert walls
        for member in members:
            member_bounds = member.geometry.world_frame_bounds
            for wall in walls:
                wall_bounds = wall.geometry.world_frame_bounds
                assert not (
                    min(member_bounds.maximum.x_m, wall_bounds.maximum.x_m)
                    - max(member_bounds.minimum.x_m, wall_bounds.minimum.x_m)
                    > 0.005
                    and min(member_bounds.maximum.y_m, wall_bounds.maximum.y_m)
                    - max(member_bounds.minimum.y_m, wall_bounds.minimum.y_m)
                    > 0.005
                    and min(member_bounds.maximum.z_m, wall_bounds.maximum.z_m)
                    - max(member_bounds.minimum.z_m, wall_bounds.minimum.z_m)
                    > 0.005
                ), (
                    f"{member.semantic_id} crosses {wall.semantic_id} in {by_id['rear.extension'].semantic_id}"
                )
