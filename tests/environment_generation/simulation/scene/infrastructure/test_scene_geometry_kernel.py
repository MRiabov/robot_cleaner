"""Independent numeric acceptance fixtures for the shared M8 geometry kernel."""

from math import sqrt

import numpy as np
import pytest

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    VerticalExtentBand,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    GeometryValidationReason,
    TriangleMeshGeometry,
    TriangleMeshReference,
    world_frame_bounds,
    world_frame_bounds_array,
)


def test_translated_axis_aligned_box_has_exact_world_bounds() -> None:
    geometry = OrientedBox(
        size_x_m=2.0,
        size_y_m=4.0,
        size_z_m=6.0,
        transform=Transform3D(
            translation=Vec3(x_m=10.0, y_m=-2.0, z_m=3.0),
        ),
    )

    assert world_frame_bounds(geometry) == Bounds3D(
        minimum=Vec3(x_m=9.0, y_m=-4.0, z_m=0.0),
        maximum=Vec3(x_m=11.0, y_m=0.0, z_m=6.0),
    )
    np.testing.assert_array_equal(
        world_frame_bounds_array(geometry),
        np.asarray(((9.0, -4.0, 0.0), (11.0, 0.0, 6.0))),
    )


def test_translated_yaw_rotated_box_has_centrally_derived_world_bounds() -> None:
    geometry = OrientedBox(
        size_x_m=2.0,
        size_y_m=4.0,
        size_z_m=6.0,
        transform=Transform3D(
            translation=Vec3(x_m=10.0, y_m=-2.0, z_m=3.0), yaw_deg=90.0
        ),
    )

    bounds = world_frame_bounds(geometry)

    assert bounds is not None
    assert bounds.minimum.x_m == pytest.approx(8.0, abs=1.0e-6)
    assert bounds.minimum.y_m == pytest.approx(-3.0, abs=1.0e-6)
    assert bounds.minimum.z_m == pytest.approx(0.0, abs=1.0e-6)
    assert bounds.maximum.x_m == pytest.approx(12.0, abs=1.0e-6)
    assert bounds.maximum.y_m == pytest.approx(-1.0, abs=1.0e-6)
    assert bounds.maximum.z_m == pytest.approx(6.0, abs=1.0e-6)


def test_sloped_roof_member_bound_is_derived_from_rotated_box_vertices() -> None:
    roof = OrientedBox(
        size_x_m=4.0,
        size_y_m=1.0,
        size_z_m=1.0,
        transform=Transform3D(pitch_deg=30.0),
    )

    bounds = world_frame_bounds(roof)

    assert bounds is not None
    horizontal = sqrt(3.0) + 0.25
    vertical = 1.0 + sqrt(3.0) / 4.0
    assert bounds.minimum.x_m == pytest.approx(-horizontal, abs=1.0e-6)
    assert bounds.maximum.x_m == pytest.approx(horizontal, abs=1.0e-6)
    assert bounds.minimum.z_m == pytest.approx(-vertical, abs=1.0e-6)
    assert bounds.maximum.z_m == pytest.approx(vertical, abs=1.0e-6)


@pytest.mark.parametrize(
    "geometry",
    (
        BoxGeometry(
            center_x_m=2.0,
            center_y_m=-1.0,
            center_z_m=3.0,
            size_x_m=4.0,
            size_y_m=2.0,
            size_z_m=1.0,
            roll_deg=17.0,
            pitch_deg=-23.0,
            yaw_deg=41.0,
        ),
        GablePrismGeometry(
            center_x_m=2.0,
            center_y_m=-1.0,
            center_z_m=3.0,
            size_x_m=4.0,
            size_y_m=2.0,
            size_z_m=1.0,
        ),
        HipRoofGeometry(
            center_x_m=2.0,
            center_y_m=-1.0,
            center_z_m=3.0,
            size_x_m=4.0,
            size_y_m=2.0,
            size_z_m=1.0,
        ),
        PolygonPaneGeometry(
            center_x_m=2.0,
            center_y_m=-1.0,
            center_z_m=3.0,
            vertices_xz_m=((-2.0, -0.5), (2.0, -0.5), (0.0, 0.5)),
            thickness_m=0.1,
            yaw_deg=31.0,
        ),
    ),
)
def test_legacy_geometry_bounds_match_their_authoritative_shared_geometry(
    geometry: BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry,
) -> None:
    expected = world_frame_bounds(geometry.shared_geometry)

    assert expected is not None
    assert geometry.world_frame_bounds == expected

    moved = geometry.model_copy(update={"center_x_m": geometry.center_x_m + 7.0})
    moved_expected = world_frame_bounds(moved.shared_geometry)
    assert moved_expected is not None
    assert moved.world_frame_bounds == moved_expected
    assert moved.world_frame_bounds != geometry.world_frame_bounds


def test_extruded_non_rectangular_polygon_and_imported_mesh_bounds_are_exact() -> None:
    polygon = ExtrudedPolygon(
        vertices_xy_m=((0.0, 0.0), (2.0, 0.0), (0.0, 1.0)),
        height_m=2.0,
        transform=Transform3D(translation=Vec3(x_m=1.0, y_m=2.0, z_m=3.0)),
    )
    mesh = TriangleMeshReference(
        mesh_id="test-mesh",
        local_bounds=Bounds3D(
            minimum=Vec3(x_m=-1.0, y_m=-2.0, z_m=-0.5),
            maximum=Vec3(x_m=3.0, y_m=4.0, z_m=1.5),
        ),
        transform=Transform3D(translation=Vec3(x_m=10.0, y_m=0.0, z_m=-1.0)),
    )

    assert world_frame_bounds(polygon) == Bounds3D(
        minimum=Vec3(x_m=1.0, y_m=2.0, z_m=2.0),
        maximum=Vec3(x_m=3.0, y_m=3.0, z_m=4.0),
    )
    assert world_frame_bounds(mesh) == Bounds3D(
        minimum=Vec3(x_m=9.0, y_m=-2.0, z_m=-1.5),
        maximum=Vec3(x_m=13.0, y_m=4.0, z_m=0.5),
    )


def test_explicit_triangle_mesh_bounds_are_derived_from_its_transformed_vertices() -> (
    None
):
    mesh = TriangleMeshGeometry(
        vertices=(
            Vec3(x_m=-1.0, y_m=0.0, z_m=0.0),
            Vec3(x_m=2.0, y_m=-2.0, z_m=0.0),
            Vec3(x_m=0.0, y_m=1.0, z_m=3.0),
            Vec3(x_m=0.0, y_m=0.0, z_m=0.0),
        ),
        faces=((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)),
        transform=Transform3D(translation=Vec3(x_m=4.0, y_m=5.0, z_m=6.0)),
    )

    assert world_frame_bounds(mesh) == Bounds3D(
        minimum=Vec3(x_m=3.0, y_m=3.0, z_m=6.0),
        maximum=Vec3(x_m=6.0, y_m=6.0, z_m=9.0),
    )


def test_transform_composition_is_local_to_parent_then_site() -> None:
    parent = Transform3D(translation=Vec3(x_m=1.0, y_m=2.0, z_m=0.0), yaw_deg=90.0)
    child = Transform3D(translation=Vec3(x_m=3.0, y_m=0.0, z_m=0.0))

    composed = parent.compose(child)

    assert composed.translation.x_m == pytest.approx(1.0, abs=1.0e-6)
    assert composed.translation.y_m == pytest.approx(5.0, abs=1.0e-6)
    assert composed.translation.z_m == pytest.approx(0.0, abs=1.0e-6)


@pytest.mark.parametrize(
    ("parent", "child", "local_point", "local_vector"),
    [
        (
            Transform3D(
                translation=Vec3(x_m=1.0, y_m=-2.0, z_m=3.0),
                roll_deg=25.0,
                pitch_deg=-35.0,
                yaw_deg=70.0,
            ),
            Transform3D(
                translation=Vec3(x_m=2.0, y_m=1.0, z_m=-1.0),
                roll_deg=-40.0,
                pitch_deg=15.0,
                yaw_deg=30.0,
            ),
            Vec3(x_m=0.3, y_m=-0.7, z_m=1.2),
            Vec3(x_m=0.4, y_m=0.8, z_m=-0.2),
        ),
        (
            Transform3D(roll_deg=-80.0, pitch_deg=40.0, yaw_deg=-120.0),
            Transform3D(roll_deg=10.0, pitch_deg=-50.0, yaw_deg=95.0),
            Vec3(x_m=-1.1, y_m=0.4, z_m=0.6),
            Vec3(x_m=0.0, y_m=1.0, z_m=0.0),
        ),
    ],
)
def test_non_commuting_transform_composition_preserves_points_vectors_and_normals(
    parent: Transform3D, child: Transform3D, local_point: Vec3, local_vector: Vec3
) -> None:
    composed = parent.compose(child)
    sequential_point = parent.apply(child.apply(local_point))
    sequential_vector = parent.apply_vector(child.apply_vector(local_vector))
    sequential_normal = parent.apply_normal(child.apply_normal(local_vector))

    for actual, expected in (
        (composed.apply(local_point), sequential_point),
        (composed.apply_vector(local_vector), sequential_vector),
        (composed.apply_normal(local_vector), sequential_normal),
    ):
        assert actual.x_m == pytest.approx(expected.x_m, abs=1.0e-6)
        assert actual.y_m == pytest.approx(expected.y_m, abs=1.0e-6)
        assert actual.z_m == pytest.approx(expected.z_m, abs=1.0e-6)


@pytest.mark.parametrize("height_m", (0.0, -0.1, float("inf"), float("nan")))
def test_malformed_extrusion_heights_have_a_stable_reason(height_m: float) -> None:
    with pytest.raises(ValueError, match=GeometryValidationReason.MALFORMED_EXTRUSION):
        ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)),
            height_m=height_m,
        )


def test_invalid_polygon_and_reversed_vertical_extent_band_reasons() -> None:
    with pytest.raises(
        ValueError, match=GeometryValidationReason.SELF_INTERSECTING_POLYGON
    ):
        ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (2.0, 2.0), (0.0, 2.0), (2.0, 0.0)),
            height_m=1.0,
        )
    with pytest.raises(ValueError, match=GeometryValidationReason.CLOCKWISE_POLYGON):
        ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (0.0, 1.0), (1.0, 0.0)), height_m=1.0
        )
    with pytest.raises(
        ValueError, match=GeometryValidationReason.REVERSED_VERTICAL_EXTENT_BAND
    ):
        VerticalExtentBand(minimum_z_m=1.0, maximum_z_m=0.0)


def test_existing_scene_geometry_migrates_deterministically_to_shared_bounds() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")

    repeated = ResidentialSceneGenerator().generate(
        101, "dublin-raised-basement-terrace"
    )

    assert scene.model_dump_json() == repeated.model_dump_json()
    assert [item.semantic_id for item in scene.objects] == [
        item.semantic_id for item in repeated.objects
    ]
    assert all(
        item.geometry.world_frame_bounds.minimum.z_m
        <= item.geometry.world_frame_bounds.maximum.z_m
        for item in scene.objects
    )
