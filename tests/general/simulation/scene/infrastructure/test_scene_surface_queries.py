"""Acceptance fixtures for central M8 surface, elevation, and support evidence."""

from robot_cleaner.shared.geometry.primitives.primitives import (
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.infrastructure.queries.surfaces import (
    SurfaceEntry,
    SurfaceQueryEngine,
    SurfaceReason,
)


def _box(identifier: str, z_m: float, *, pitch_deg: float = 0.0) -> SurfaceEntry:
    return SurfaceEntry(
        geometry_id=identifier,
        geometry=OrientedBox(
            size_x_m=4.0,
            size_y_m=4.0,
            size_z_m=0.2,
            transform=Transform3D(
                translation=Vec3(x_m=0.0, y_m=0.0, z_m=z_m), pitch_deg=pitch_deg
            ),
        ),
    )


def test_flat_sloped_stepped_and_multiple_candidate_surfaces_choose_geometry_evidence() -> (
    None
):
    engine = SurfaceQueryEngine(
        (_box("flat", 0.0), _box("step", 1.0), _box("slope", 2.0, pitch_deg=15.0))
    )

    flat = engine.query(Vec3(x_m=0.0, y_m=0.0, z_m=0.1))
    stepped = engine.query(Vec3(x_m=0.0, y_m=0.0, z_m=1.1))
    sloped = engine.query(Vec3(x_m=0.5, y_m=0.0, z_m=2.3))

    assert flat.geometry_id == "flat"
    assert stepped.geometry_id == "step"
    assert sloped.geometry_id == "slope"
    assert sloped.normal is not None and sloped.normal.x_m != 0.0
    assert sloped.grade_rad is not None and sloped.grade_rad > 0.0


def test_height_field_and_overhang_choose_support_below_the_query_point() -> None:
    terrain = HeightFieldTerrain(
        semantic_id="terrain.fixture",
        origin_x_m=0.0,
        origin_y_m=0.0,
        horizontal_scale_m=1.0,
        vertical_scale_m=0.1,
        height_samples=((0, 0, 0), (0, 5, 10), (0, 10, 20)),
    )
    engine = SurfaceQueryEngine((_box("overhang", 3.0),), terrain)

    terrain_result = engine.query(Vec3(x_m=1.0, y_m=1.0, z_m=0.5))
    overhang_result = engine.query(Vec3(x_m=0.0, y_m=0.0, z_m=0.2))

    assert terrain_result.geometry_id == "terrain.fixture"
    assert terrain_result.normal is not None and terrain_result.normal.z_m > 0.0
    assert overhang_result.geometry_id == "terrain.fixture"


def test_floating_embedment_and_unsupported_return_distinct_reasons() -> None:
    engine = SurfaceQueryEngine((_box("flat", 0.0),))

    floating = engine.query(Vec3(x_m=0.0, y_m=0.0, z_m=1.0))
    embedded = engine.query(Vec3(x_m=0.0, y_m=0.0, z_m=-1.0))
    unsupported = engine.query(Vec3(x_m=10.0, y_m=10.0, z_m=0.0))

    assert floating.reason is SurfaceReason.FLOATING
    assert embedded.reason is SurfaceReason.EMBEDDED
    assert unsupported.reason is SurfaceReason.UNSUPPORTED
    assert engine.support_footprint(Vec3(x_m=0.0, y_m=0.0, z_m=0.1), 0.5)


def test_surface_results_are_invariant_under_geometry_id_renaming() -> None:
    first = SurfaceQueryEngine((_box("wall-or-car", 0.0),)).query(
        Vec3(x_m=0.0, y_m=0.0, z_m=0.1)
    )
    second = SurfaceQueryEngine((_box("window-or-shed", 0.0),)).query(
        Vec3(x_m=0.0, y_m=0.0, z_m=0.1)
    )

    assert (first.height_m, first.normal, first.grade_rad, first.reason) == (
        second.height_m,
        second.normal,
        second.grade_rad,
        second.reason,
    )
