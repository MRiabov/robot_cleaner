"""Independent numeric acceptance fixtures for the shared M8 geometry kernel."""

from math import sqrt

import pytest

from robot_cleaner.domain.scene_geometry import (
    Bounds3D,
    ExtrudedPolygon,
    OrientedBox,
    Transform3D,
    TriangleMeshReference,
    Vec3,
    world_bounds,
)
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator


def test_translated_yaw_rotated_box_has_centrally_derived_world_bounds() -> None:
    geometry = OrientedBox(
        size_x_m=2.0,
        size_y_m=4.0,
        size_z_m=6.0,
        transform=Transform3D(
            translation=Vec3(x_m=10.0, y_m=-2.0, z_m=3.0), yaw_deg=90.0
        ),
    )

    bounds = world_bounds(geometry)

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

    bounds = world_bounds(roof)

    assert bounds is not None
    horizontal = sqrt(3.0) + 0.25
    vertical = 1.0 + sqrt(3.0) / 4.0
    assert bounds.minimum.x_m == pytest.approx(-horizontal, abs=1.0e-6)
    assert bounds.maximum.x_m == pytest.approx(horizontal, abs=1.0e-6)
    assert bounds.minimum.z_m == pytest.approx(-vertical, abs=1.0e-6)
    assert bounds.maximum.z_m == pytest.approx(vertical, abs=1.0e-6)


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

    assert world_bounds(polygon) == Bounds3D(
        minimum=Vec3(x_m=1.0, y_m=2.0, z_m=2.0),
        maximum=Vec3(x_m=3.0, y_m=3.0, z_m=4.0),
    )
    assert world_bounds(mesh) == Bounds3D(
        minimum=Vec3(x_m=9.0, y_m=-2.0, z_m=-1.5),
        maximum=Vec3(x_m=13.0, y_m=4.0, z_m=0.5),
    )


def test_transform_composition_is_local_to_parent_then_site() -> None:
    parent = Transform3D(translation=Vec3(x_m=1.0, y_m=2.0, z_m=0.0), yaw_deg=90.0)
    child = Transform3D(translation=Vec3(x_m=3.0, y_m=0.0, z_m=0.0))

    composed = parent.compose(child)

    assert composed.translation.x_m == pytest.approx(1.0, abs=1.0e-6)
    assert composed.translation.y_m == pytest.approx(5.0, abs=1.0e-6)
    assert composed.translation.z_m == pytest.approx(0.0, abs=1.0e-6)


def test_multiaxis_transform_composition_matches_sequential_application() -> None:
    """Composition must preserve rigid rotation, not add Euler-angle components."""
    parent = Transform3D(
        translation=Vec3(x_m=1.0, y_m=-2.0, z_m=0.5),
        roll_deg=35.0,
        pitch_deg=-20.0,
        yaw_deg=70.0,
    )
    child = Transform3D(
        translation=Vec3(x_m=-0.4, y_m=0.9, z_m=1.2),
        roll_deg=-15.0,
        pitch_deg=40.0,
        yaw_deg=25.0,
    )
    point = Vec3(x_m=0.7, y_m=-1.1, z_m=2.3)

    sequential = parent.apply(child.apply(point))
    composed = parent.compose(child).apply(point)

    assert composed.x_m == pytest.approx(sequential.x_m, abs=1.0e-9)
    assert composed.y_m == pytest.approx(sequential.y_m, abs=1.0e-9)
    assert composed.z_m == pytest.approx(sequential.z_m, abs=1.0e-9)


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
        item.geometry.world_bounds.minimum.z_m <= item.geometry.world_bounds.maximum.z_m
        for item in scene.objects
    )
