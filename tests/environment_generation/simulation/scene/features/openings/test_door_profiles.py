"""Door profile variety and transparent-glazing partition regressions."""

from typing import cast

import pytest

from robot_cleaner.simulation.scene.features.openings.door_profiles import (
    DoorArrangementId,
    DoorOpeningPanelPart,
    DoorOpeningPanelProfile,
    extension_door_opening_panel_arrangement,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObject


def test_main_house_uses_distinct_front_rear_and_side_door_profiles() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-zero-setback-bay")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert "door-profile:paired-upper-lights" in by_id["house.door.front"].tags
    assert "door-profile:full-light" in by_id["house.door.rear"].tags
    assert "door-profile:narrow-side-light" in by_id["house.door.side.east"].tags
    assert "house.door.front.glazing.east" in by_id


@pytest.mark.parametrize(
    ("seed", "profile_id", "door_roots"),
    (
        (
            202,
            "dublin-zero-setback-bay",
            ("house.door.front", "house.door.rear", "house.door.side.east"),
        ),
        (
            101,
            "tralee-multi-glazed-bungalow",
            ("rear.extension.wall.garden-facing.door.1",),
        ),
    ),
)
def test_glazed_doors_have_no_opaque_leaf_backing(
    seed: int, profile_id: str, door_roots: tuple[str, ...]
) -> None:
    scene = ResidentialSceneGenerator().generate(seed, profile_id)

    for root in door_roots:
        leaf_parts = tuple(
            item
            for item in scene.objects
            if (item.semantic_id == root or item.semantic_id.startswith(f"{root}."))
            and "door-opening-panel-member" in item.tags
        )
        glazing = tuple(
            item
            for item in scene.objects
            if item.semantic_id.startswith(f"{root}.") and "door-glazing" in item.tags
        )
        assert leaf_parts
        assert glazing
        assert not any(
            _overlaps_in_leaf_plane(member, pane)
            for member in leaf_parts
            for pane in glazing
        )


def test_rear_extensions_include_french_and_sliding_patio_arrangements() -> None:
    french = ResidentialSceneGenerator().generate(202, "dublin-zero-setback-bay")
    sliding = ResidentialSceneGenerator().generate(101, "tralee-reference-10")
    root = "rear.extension.wall.garden-facing.door.1"

    french_by_id = {item.semantic_id: item for item in french.objects}
    sliding_by_id = {item.semantic_id: item for item in sliding.objects}
    assert "door-arrangement:french-pair" in french_by_id[root].tags
    assert f"{root}.opening-panel.east.glazing" in french_by_id
    assert {f"{root}.handle.west", f"{root}.handle.east"} <= set(french_by_id)
    assert "door-arrangement:sliding-patio" in sliding_by_id[root].tags
    assert f"{root}.panel.sliding.glazing" in sliding_by_id
    assert {
        f"{root}.track.inner.bottom",
        f"{root}.track.outer.bottom",
        f"{root}.track.inner.top",
        f"{root}.track.outer.top",
        f"{root}.handle.sliding",
    } <= set(sliding_by_id)
    assert (
        sliding_by_id[f"{root}.glazing"].geometry.center_y_m
        != sliding_by_id[f"{root}.panel.sliding.glazing"].geometry.center_y_m
    )


def test_door_profile_rejects_an_opaque_slab_behind_glazing() -> None:
    with pytest.raises(
        ValueError, match="DOOR_PROFILE_OPAQUE_BACKING_OVERLAPS_GLAZING"
    ):
        DoorOpeningPanelProfile(
            "full-light",
            (
                DoorOpeningPanelPart(
                    "", "solid", 0.0, 0.0, 1.0, 1.0, MountingSurfaceMaterial.TIMBER
                ),
                DoorOpeningPanelPart(
                    "glazing",
                    "glazing",
                    0.0,
                    0.2,
                    0.5,
                    0.6,
                    MountingSurfaceMaterial.GLASS,
                ),
            ),
        )


def test_unknown_door_arrangement_fails_closed() -> None:
    with pytest.raises(ValueError, match="DOOR_ARRANGEMENT_UNSUPPORTED"):
        extension_door_opening_panel_arrangement(
            cast(DoorArrangementId, "folding-wall")
        )


def _overlaps_in_leaf_plane(first: SceneObject, second: SceneObject) -> bool:
    """Ignore depth and detect the opaque backing pattern seen through glass."""
    first_bounds = first.geometry.world_frame_bounds
    second_bounds = second.geometry.world_frame_bounds
    lateral_overlap = (
        min(first_bounds.maximum.x_m, second_bounds.maximum.x_m)
        - max(first_bounds.minimum.x_m, second_bounds.minimum.x_m)
        > 1.0e-9
        if second.geometry.size_x_m > second.geometry.size_y_m
        else min(first_bounds.maximum.y_m, second_bounds.maximum.y_m)
        - max(first_bounds.minimum.y_m, second_bounds.minimum.y_m)
        > 1.0e-9
    )
    vertical_overlap = (
        min(first_bounds.maximum.z_m, second_bounds.maximum.z_m)
        - max(first_bounds.minimum.z_m, second_bounds.minimum.z_m)
        > 1.0e-9
    )
    return lateral_overlap and vertical_overlap
