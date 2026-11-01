"""O4 complex glazing regression coverage."""

from math import radians, sin

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.glazing.projected_glazing import (
    _add_canted_bay,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.features.openings.openings import (
    build_front_openings,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseLevel,
    HouseShellProfile,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType


def _yaw_deg(scene_object: SceneObject) -> float:
    """Read the oriented yaw of a pane or member geometry."""
    geometry = scene_object.geometry
    assert isinstance(geometry, (BoxGeometry, PolygonPaneGeometry))
    return geometry.yaw_deg


def test_o4_wide_bungalow_expands_to_four_separate_front_apertures() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    identifiers = {item.semantic_id for item in scene.objects}

    aperture_stems = (
        "house.window.front.left",
        "house.window.front.centre-west",
        "house.window.front.centre-east",
        "house.window.front.right",
        "house.window.rear.west",
        "house.window.rear.east",
        "house.window.side.east.front",
        "house.window.side.east.rear",
    )
    assert all(f"{stem}.pane" in identifiers for stem in aperture_stems)
    assert len(aperture_stems) >= 8
    assert not any(identifier.startswith("house.bay.") for identifier in identifiers)


def test_o4_frontage_grammar_supports_six_independent_window_apertures() -> None:
    profile = HouseShellProfile(
        width_m=18.2,
        depth_m=6.0,
        eaves_z_m=3.45,
        roof_pitch_deg=29.0,
        front_y_m=7.7,
        levels=(HouseLevel("ground", 0.1),),
        entrance_level="ground",
        front_window_count=6,
    )

    openings = build_front_openings(profile)
    windows = [opening for opening in openings if not opening.is_door]
    intervals = sorted(
        (
            opening.centre_u_m - opening.width_m / 2.0,
            opening.centre_u_m + opening.width_m / 2.0,
        )
        for opening in openings
    )

    assert len(windows) == 6
    assert all(
        left_end < right_start
        for (_, left_end), (right_start, _) in zip(intervals, intervals[1:])
    )


def test_o4_two_storey_wide_house_has_three_windows_on_each_front_and_rear_storey() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-12")
    identifiers = {item.semantic_id for item in scene.objects}

    for elevation, names in (
        ("front", ("left", "centre-west", "right")),
        ("rear", ("west", "centre", "east")),
    ):
        assert all(
            f"house.window.{elevation}.{name}.pane" in identifiers for name in names
        )
        upper_names = ("left", "centre", "right") if elevation == "front" else names
        assert all(
            f"house.window.{elevation}.upper.{name}.pane" in identifiers
            for name in upper_names
        )

    assert any("picture-with-sidelights" in item.tags for item in scene.objects)
    assert any("sash-two-part" in item.tags for item in scene.objects)


def test_o4_canted_bay_has_three_window_faces_and_exact_45_degree_walls() -> None:
    scene = ResidentialSceneGenerator().generate(701, "dublin-zero-setback-bay")
    by_id = {item.semantic_id: item for item in scene.objects}
    panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.")
        and item.scene_object_type is SceneObjectType.PANE
        and "lower" in item.tags
    ]

    assert len(panes) == 3
    assert all("complex-glazing" in item.tags for item in panes)
    assert all(item.geometry.size_x_m < 0.90 for item in panes)
    side_panes = [item for item in panes if "side." in item.semantic_id]
    assert len(side_panes) == 2
    assert all(item.geometry.size_x_m < 0.40 for item in side_panes)
    assert all(abs(_yaw_deg(item)) == pytest.approx(45.0) for item in side_panes)
    side_walls = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.side.")
        and item.scene_object_type is SceneObjectType.BAY
    ]
    assert side_walls
    assert all(abs(_yaw_deg(item)) == pytest.approx(45.0) for item in side_walls)
    corner_piers = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.joint.")
    ]
    assert {item.semantic_id for item in corner_piers} == {
        "house.bay.joint.rear.west",
        "house.bay.joint.front.west",
        "house.bay.joint.front.east",
        "house.bay.joint.rear.east",
    }
    assert all(
        item.material is MountingSurfaceMaterial.BRICK and "corner-pier" in item.tags
        for item in corner_piers
    )
    assert any(
        item.material is MountingSurfaceMaterial.BRICK and "masonry-pier" in item.tags
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.")
    )
    assert not any(
        item.semantic_id.startswith("house.window.front.right.")
        and not item.semantic_id.startswith("house.window.front.upper.right.")
        for item in scene.objects
    )
    assert any(
        item.semantic_id.startswith("house.window.front.upper.right.")
        for item in scene.objects
    )
    assert any(
        item.semantic_id.endswith(".front.lower.frame.mullion")
        and "exterior-member" in item.tags
        for item in by_id.values()
    )
    roof = by_id["house.bay.roof"]
    assert "flat-cap" in roof.tags
    elevation = by_id["house.foundation.plinth"].geometry.world_frame_bounds
    bay_members = [
        item for item in scene.objects if item.semantic_id.startswith("house.bay")
    ]
    assert all(
        item.geometry.world_frame_bounds.minimum.x_m >= elevation.minimum.x_m
        and item.geometry.world_frame_bounds.maximum.x_m <= elevation.maximum.x_m
        for item in bay_members
    )
    corner_reveal_m = elevation.maximum.x_m - max(
        item.geometry.world_frame_bounds.maximum.x_m for item in bay_members
    )
    assert 0.5 <= corner_reveal_m <= 0.7


def test_o4_canted_bay_can_continue_through_both_storeys() -> None:
    scene = ResidentialSceneGenerator().generate(
        701, "tralee-car-occluded-hardstanding"
    )
    panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.")
        and item.scene_object_type is SceneObjectType.PANE
    ]

    assert len(panes) == 6
    assert sum("lower" in item.tags for item in panes) == 3
    assert sum("upper" in item.tags for item in panes) == 3
    assert not any(
        item.semantic_id.startswith("house.window.front.right.")
        or item.semantic_id.startswith("house.window.front.upper.right.")
        for item in scene.objects
    )
    roof = next(item for item in scene.objects if item.semantic_id == "house.bay.roof")
    assert "2-storey" in roof.tags
    elevation = next(
        item for item in scene.objects if item.semantic_id == "house.foundation.plinth"
    ).geometry.world_frame_bounds
    bay_members = [
        item for item in scene.objects if item.semantic_id.startswith("house.bay")
    ]
    assert all(
        item.geometry.world_frame_bounds.minimum.x_m >= elevation.minimum.x_m
        and item.geometry.world_frame_bounds.maximum.x_m <= elevation.maximum.x_m
        for item in bay_members
    )
    corner_reveal_m = elevation.maximum.x_m - max(
        item.geometry.world_frame_bounds.maximum.x_m for item in bay_members
    )
    assert 0.5 <= corner_reveal_m <= 0.7


def test_o4_canted_bay_supports_a_more_fully_glazed_window_style() -> None:
    profile = HouseShellProfile(
        width_m=10.0,
        depth_m=5.4,
        eaves_z_m=5.6,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        levels=(HouseLevel("ground", 0.1), HouseLevel("upper", 2.9)),
        entrance_level="ground",
        has_bay=True,
        bay_count=1,
        bay_window_style="full",
    )
    objects: list[SceneObject] = []

    _add_canted_bay(
        objects,
        profile,
        backing_width_m=1.4,
        front_elevation_left_x_m=-5.0,
        front_elevation_right_x_m=5.0,
    )

    lower_panes = [
        item
        for item in objects
        if item.scene_object_type is SceneObjectType.PANE and "lower" in item.tags
    ]
    assert len(lower_panes) == 3
    assert all(item.geometry.size_z_m == pytest.approx(2.0) for item in lower_panes)
    assert all(
        item.material is MountingSurfaceMaterial.BRICK
        for item in objects
        if "corner-pier" in item.tags
    )

    generated = ResidentialSceneGenerator().generate(701, "dublin-mixed-lawn-drive-row")
    generated_lower_panes = [
        item
        for item in generated.objects
        if item.semantic_id.startswith("house.bay.")
        and item.scene_object_type is SceneObjectType.PANE
        and "lower" in item.tags
    ]
    assert len(generated_lower_panes) == 3
    assert all(
        item.geometry.size_z_m == pytest.approx(2.0) for item in generated_lower_panes
    )


@pytest.mark.parametrize(("house_storeys", "bay_storeys"), ((2, 0), (2, 3), (1, 2)))
def test_o4_canted_bay_rejects_an_invalid_storey_count(
    house_storeys: int, bay_storeys: int
) -> None:
    profile = HouseShellProfile(
        width_m=10.0,
        depth_m=5.4,
        eaves_z_m=5.6,
        roof_pitch_deg=33.0,
        front_y_m=7.8,
        levels=(HouseLevel("ground", 0.1),)
        + ((HouseLevel("upper", 2.9),) if house_storeys == 2 else ()),
        entrance_level="ground",
        has_bay=True,
        bay_count=1,
        bay_storeys=bay_storeys,
    )

    with pytest.raises(ValueError, match="CANTED_BAY_STOREYS_OUT_OF_RANGE"):
        _add_canted_bay(
            [],
            profile,
            backing_width_m=1.4,
            front_elevation_left_x_m=-5.0,
            front_elevation_right_x_m=5.0,
        )


def test_o4_conservatory_retains_non_target_panes_and_physical_mullions() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.rear.pane.")
    ]
    mullions = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.rear.mullion.")
    ]

    assert len(panes) == 3
    assert all(
        item.scene_object_type is SceneObjectType.PANE and item.reachable is False
        for item in panes
    )
    assert len(mullions) == 4
    assert all(
        item.scene_object_type is SceneObjectType.WINDOW_FRAME for item in mullions
    )
    extension = next(
        item for item in scene.objects if item.semantic_id == "rear.extension"
    )
    foundation = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.conservatory.foundation"
    )
    outer_base_rail = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.conservatory.base-rail.outer"
    )
    assert all(
        pane.geometry.world_frame_bounds.minimum.y_m
        >= extension.geometry.world_frame_bounds.maximum.y_m
        for pane in panes
    )
    assert (
        abs(
            foundation.geometry.world_frame_bounds.maximum.z_m
            - foundation.geometry.world_frame_bounds.minimum.z_m
            - 0.20
        )
        <= 1.0e-9
    )
    assert all(
        abs(
            pane.geometry.world_frame_bounds.minimum.z_m
            - foundation.geometry.world_frame_bounds.maximum.z_m
        )
        <= 1.0e-9
        for pane in panes
    )
    assert outer_base_rail.geometry.world_frame_bounds.minimum.y_m <= min(
        pane.geometry.world_frame_bounds.maximum.y_m for pane in panes
    )
    assert outer_base_rail.geometry.world_frame_bounds.maximum.y_m >= max(
        pane.geometry.world_frame_bounds.minimum.y_m for pane in panes
    )
    side_panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.side.")
    ]
    roof_panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.roof.")
    ]
    assert len(side_panes) == 2
    assert len(roof_panes) == 2
    assert all("multi-plane" in item.tags for item in (*side_panes, *roof_panes))
    # The roof is two pitched panes meeting at a ridge, not two panes rolled the
    # same way: a pair rolled together leaves a strip of sky between them and a
    # raked edge no wall reaches.
    roof_boxes = [
        item.geometry for item in roof_panes if isinstance(item.geometry, BoxGeometry)
    ]
    assert len(roof_boxes) == 2
    assert all(geometry.roll_deg == 0.0 for geometry in roof_boxes)
    assert sorted(geometry.pitch_deg for geometry in roof_boxes) == [-20.0, 20.0]


def _slope_end_z_m(geometry: BoxGeometry, end: float) -> float:
    """Return the world z of a pitched pane's edge: +1 is its +x end."""
    return geometry.center_z_m - end * geometry.size_x_m / 2.0 * sin(
        radians(geometry.pitch_deg)
    )


def test_o4_conservatory_panes_and_roof_close_their_members() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}

    def bounds(identifier: str) -> Bounds3D:
        return by_id[identifier].geometry.world_frame_bounds

    panes = [bounds(f"house.conservatory.rear.pane.{index}") for index in (1, 2, 3)]
    mullions = [
        bounds(f"house.conservatory.rear.mullion.{index}") for index in range(1, 5)
    ]
    # Every pane edge lands on a mullion face; a 4 cm slot beside each mullion
    # was the defect this pins.
    assert mullions[0].maximum.x_m == pytest.approx(panes[0].minimum.x_m)
    assert mullions[1].minimum.x_m == pytest.approx(panes[0].maximum.x_m)
    assert mullions[1].maximum.x_m == pytest.approx(panes[1].minimum.x_m)
    assert mullions[2].minimum.x_m == pytest.approx(panes[1].maximum.x_m)
    assert mullions[2].maximum.x_m == pytest.approx(panes[2].minimum.x_m)
    assert mullions[3].minimum.x_m == pytest.approx(panes[2].maximum.x_m)

    eave = max(pane.maximum.z_m for pane in panes)
    eave_rail = bounds("house.conservatory.frame.eave.front")
    west_eave_rail = bounds("house.conservatory.frame.eave.west")
    ridge = bounds("house.conservatory.frame.ridge")
    west_roof = bounds("house.conservatory.roof.pane.1")
    east_roof = bounds("house.conservatory.roof.pane.2")
    # The roof starts on the eave rail, not above the wall top, and its two
    # panes stop at the ridge cap instead of leaving a strip of sky between them.
    assert west_roof.minimum.z_m == pytest.approx(eave, abs=0.02)
    assert east_roof.minimum.z_m == pytest.approx(eave, abs=0.02)
    assert west_roof.minimum.x_m <= west_eave_rail.maximum.x_m
    assert ridge.minimum.x_m <= west_roof.maximum.x_m <= ridge.maximum.x_m
    assert ridge.minimum.x_m <= east_roof.minimum.x_m <= ridge.maximum.x_m
    # The roof rises to the ridge. A pair pitched the other way reads as a
    # valley with the ridge cap floating over it, which is what a reviewer saw.
    ridge_centre_x_m = (ridge.minimum.x_m + ridge.maximum.x_m) / 2.0
    for geometry in (
        by_id["house.conservatory.roof.pane.1"].geometry,
        by_id["house.conservatory.roof.pane.2"].geometry,
    ):
        assert isinstance(geometry, BoxGeometry)
        outer_end = -1.0 if geometry.center_x_m < ridge_centre_x_m else 1.0
        assert _slope_end_z_m(geometry, -outer_end) > _slope_end_z_m(
            geometry, outer_end
        )
    assert west_roof.maximum.z_m == pytest.approx(east_roof.maximum.z_m)
    assert ridge.maximum.z_m >= west_roof.maximum.z_m
    assert eave_rail.minimum.z_m <= eave <= eave_rail.maximum.z_m

    gable = bounds("house.conservatory.gable.front.pane")
    ridge_centre_z_m = (ridge.minimum.z_m + ridge.maximum.z_m) / 2.0
    assert gable.maximum.z_m == pytest.approx(ridge_centre_z_m, abs=0.02)
    assert (
        gable.maximum.x_m - gable.minimum.x_m
        >= west_roof.maximum.x_m - west_roof.minimum.x_m
    )


def test_o4_conservatory_replaces_the_apertures_it_covers() -> None:
    """A window half under a conservatory wall is cut open, not merged."""
    scene = ResidentialSceneGenerator().generate(
        1944685605, "tralee-multi-glazed-bungalow"
    )
    by_id = {item.semantic_id: item for item in scene.objects}
    conservatory = by_id["house.conservatory.foundation"].geometry.world_frame_bounds

    windows = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("rear.extension.wall.garden-facing.window.")
        and item.semantic_id.endswith(".frame.bottom")
    ]
    for window in windows:
        bounds = window.geometry.world_frame_bounds
        assert (
            bounds.maximum.x_m <= conservatory.minimum.x_m
            or bounds.minimum.x_m >= conservatory.maximum.x_m
        ), f"{window.semantic_id} is cut by the conservatory"

    # The door the conservatory covers stays: it opens into the glazed room.
    threshold = by_id[
        "rear.extension.wall.garden-facing.door.1.threshold"
    ].geometry.world_frame_bounds
    assert conservatory.minimum.x_m < threshold.minimum.x_m
    assert threshold.maximum.x_m < conservatory.maximum.x_m


def test_o4_gable_glazing_is_a_triangular_mesh_not_a_box_fallback() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    pane = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.window.gable.front.pane.triangle"
    )

    assert isinstance(pane.geometry, GablePrismGeometry)
    assert {"triangular-pane", "complex-glazing", "non-target"} <= set(pane.tags)


def test_o4_supported_shaped_panes_keep_exact_outlines_and_physical_surrounds() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-13")
    by_id = {item.semantic_id: item for item in scene.objects}

    for form in ("arch", "circle", "ellipse", "trapezoid"):
        pane = by_id[f"house.window.complex.{form}.pane"]
        assert isinstance(pane.geometry, PolygonPaneGeometry)
        assert pane.geometry.shared_geometry.geometry_type == "EXTRUDED_POLYGON"
        assert {"complex-glazing", "exact-outline", "non-target"} <= set(pane.tags)
        surround = [
            item
            for item in scene.objects
            if item.semantic_id.startswith(f"house.window.complex.{form}.frame.")
        ]
        assert len(surround) == 4
        assert all("exterior-member" in item.tags for item in surround)


def test_o4_projected_and_high_glazing_classes_are_real_separate_panes() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-13")
    by_id = {item.semantic_id: item for item in scene.objects}

    expected = (
        "house.bow-bay.pane.west",
        "house.bow-bay.pane.front",
        "house.bow-bay.pane.east",
        "house.corner-oriel.front.pane",
        "house.corner-oriel.side.pane",
        "house.corner-oriel.corner.pane",
        "house.dormer.pane",
        "house.clerestory.pane",
    )
    assert all(
        by_id[semantic_id].scene_object_type is SceneObjectType.PANE
        for semantic_id in expected
    )
    assert all(by_id[semantic_id].reachable is False for semantic_id in expected)
    bow_panes = [by_id[semantic_id] for semantic_id in expected[:3]]
    assert all("true-divided-light" in item.tags for item in bow_panes)
    assert all(isinstance(item.geometry, BoxGeometry) for item in bow_panes)
    assert (
        len(
            {
                item.geometry.yaw_deg
                for item in bow_panes
                if isinstance(item.geometry, BoxGeometry)
            }
        )
        == 3
    )
    assert {"dormer", "clerestory"} <= {
        tag for semantic_id in expected for tag in by_id[semantic_id].tags
    }
    clerestory = by_id["house.clerestory.pane"]
    east_facade_maximum_x_m = max(
        item.geometry.world_frame_bounds.maximum.x_m
        for item in scene.objects
        if item.semantic_id.startswith("house.elevation.east.")
    )
    assert clerestory.geometry.world_frame_bounds.minimum.x_m >= east_facade_maximum_x_m
