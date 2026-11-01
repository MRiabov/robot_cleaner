"""Acceptance fixtures for generic M8 spatial index and query semantics."""

from random import Random

import numpy as np
import pytest

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    HeightFieldReference,
    SceneGeometry,
    TriangleMeshGeometry,
    TriangleMeshReference,
)
from robot_cleaner.simulation.scene.infrastructure.queries import (
    spatial as spatial_queries,
)
from robot_cleaner.simulation.scene.infrastructure.queries.spatial import (
    QueryClassification,
    SpatialEntry,
    SpatialIndex,
)


def _box(
    identifier: str, x_m: float, y_m: float, z_m: float, *, yaw_deg: float = 0.0
) -> SpatialEntry:
    return SpatialEntry(
        geometry_id=identifier,
        geometry=OrientedBox(
            size_x_m=2.0,
            size_y_m=1.0,
            size_z_m=1.0,
            transform=Transform3D(
                translation=Vec3(x_m=x_m, y_m=y_m, z_m=z_m), yaw_deg=yaw_deg
            ),
        ),
    )


def test_exact_oriented_queries_distinguish_rotated_vertical_touching_contained_and_disjoint() -> (
    None
):
    first = _box("first", 0.0, 0.0, 0.0)
    rotated = _box("rotated", 1.2, 0.0, 0.0, yaw_deg=45.0)
    separated = _box("separated", 0.0, 0.0, 2.0)
    touching = _box("touching", 2.0, 0.0, 0.0)
    disjoint = _box("disjoint", 5.0, 0.0, 0.0)
    contained = SpatialEntry(
        geometry_id="contained",
        geometry=OrientedBox(
            size_x_m=0.5,
            size_y_m=0.5,
            size_z_m=0.5,
            transform=Transform3D(),
        ),
    )
    index = SpatialIndex((first, rotated, separated, touching, disjoint, contained))

    assert index.query("first", "rotated").intersects
    assert not index.query("first", "separated").intersects
    assert index.query("first", "touching").intersects
    assert index.query("first", "contained").intersects
    result = index.query("first", "disjoint")
    assert result.classification is QueryClassification.CONSERVATIVE
    assert not result.intersects
    assert result.distance_m > 0.0
    assert result.reason == "ORIENTED_BOX_SAT_WITH_AABB_CLEARANCE_LOWER_BOUND"


def test_broad_phase_contains_every_exact_intersection_over_one_thousand_sets() -> None:
    random = Random(20260712)
    for set_index in range(1_000):
        entries = tuple(
            _box(
                f"{set_index}.{index}",
                random.uniform(-5.0, 5.0),
                random.uniform(-5.0, 5.0),
                random.uniform(-1.0, 1.0),
                yaw_deg=random.uniform(-90.0, 90.0),
            )
            for index in range(5)
        )
        index = SpatialIndex(entries)
        candidate_ids = {
            (first.geometry_id, second.geometry_id)
            for first, second in index.broad_phase_pairs()
        }
        for first_index, first in enumerate(entries):
            for second in entries[first_index + 1 :]:
                result = index.query(first.geometry_id, second.geometry_id)
                if result.intersects:
                    assert (first.geometry_id, second.geometry_id) in candidate_ids


def test_index_computes_each_immutable_world_bound_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entries = tuple(_box(str(index), index * 0.5, 0.0, 0.0) for index in range(4))
    original = spatial_queries.world_frame_bounds_array
    calls: dict[int, int] = {}

    def counted_world_bounds(geometry: SceneGeometry) -> np.ndarray | None:
        calls[id(geometry)] = calls.get(id(geometry), 0) + 1
        return original(geometry)

    monkeypatch.setattr(
        spatial_queries, "world_frame_bounds_array", counted_world_bounds
    )
    index = SpatialIndex(entries)

    index.broad_phase_pairs()
    index.broad_phase_pairs()
    index.query("0", "1")

    assert calls == {id(entry.geometry): 1 for entry in entries}


def test_generic_query_results_do_not_depend_on_semantic_labels() -> None:
    first = _box("geometry-a", 0.0, 0.0, 0.0)
    second = _box("geometry-b", 3.0, 0.0, 0.0)
    renamed_first = _box("customer-car-or-window", 0.0, 0.0, 0.0)
    renamed_second = _box("garden-shed-or-pane", 3.0, 0.0, 0.0)

    original = SpatialIndex((first, second)).query("geometry-a", "geometry-b")
    renamed = SpatialIndex((renamed_first, renamed_second)).query(
        "customer-car-or-window", "garden-shed-or-pane"
    )

    assert (original.classification, original.intersects, original.distance_m) == (
        renamed.classification,
        renamed.intersects,
        renamed.distance_m,
    )


def test_index_derives_current_generated_scene_entries_without_semantic_bounds() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    index = SpatialIndex(
        tuple(
            SpatialEntry(
                geometry_id=item.semantic_id,
                geometry=item.geometry.shared_geometry,
            )
            for item in scene.objects
        )
    )

    candidates = index.broad_phase_pairs()

    assert candidates
    assert all(first.geometry_id != second.geometry_id for first, second in candidates)


def test_point_ray_and_visibility_queries_declare_exact_and_conservative_cases() -> (
    None
):
    box = _box("box", 0.0, 0.0, 0.0, yaw_deg=30.0)
    extrusion = SpatialEntry(
        geometry_id="extrusion",
        geometry=ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (2.0, 0.0), (0.0, 2.0)),
            height_m=2.0,
            transform=Transform3D(translation=Vec3(x_m=4.0, y_m=0.0, z_m=0.0)),
        ),
    )
    index = SpatialIndex((box, extrusion))

    contained = index.contains_point("box", Vec3(x_m=0.0, y_m=0.0, z_m=0.0))
    outside = index.contains_point("extrusion", Vec3(x_m=5.8, y_m=1.8, z_m=0.0))
    hit = index.raycast(
        "box", Vec3(x_m=-4.0, y_m=0.0, z_m=0.0), Vec3(x_m=1.0, y_m=0.0, z_m=0.0)
    )
    blocked = index.visible_from(
        Vec3(x_m=-4.0, y_m=0.0, z_m=0.0), Vec3(x_m=4.0, y_m=0.0, z_m=0.0)
    )

    assert contained.classification is QueryClassification.EXACT
    assert contained.contained
    assert outside.classification is QueryClassification.EXACT
    assert not outside.contained
    assert hit.classification is QueryClassification.EXACT
    assert hit.hit and hit.distance_m is not None and hit.distance_m > 0.0
    assert blocked.classification is QueryClassification.EXACT
    assert not blocked.visible
    assert blocked.blocking_geometry_id == "box"


def test_vertical_support_contact_is_exact_for_a_box_and_rejects_a_gap() -> None:
    ground = SpatialEntry(
        geometry_id="ground",
        geometry=OrientedBox(
            size_x_m=8.0,
            size_y_m=8.0,
            size_z_m=0.2,
            transform=Transform3D(translation=Vec3(x_m=0.0, y_m=0.0, z_m=-0.1)),
        ),
    )
    index = SpatialIndex((ground,))

    supported = index.support_at("ground", Vec3(x_m=0.0, y_m=0.0, z_m=0.0))
    floating = index.support_at("ground", Vec3(x_m=0.0, y_m=0.0, z_m=0.5))

    assert supported.classification is QueryClassification.EXACT
    assert supported.supported
    assert supported.vertical_gap_m is not None and supported.vertical_gap_m <= 1.0e-12
    assert not floating.supported
    assert floating.reason == "UNSUPPORTED_CONTACT_POINT"


def test_all_geometry_forms_declare_exact_conservative_or_unsupported_queries() -> None:
    """Independent fixtures cover every currently supported shared geometry form."""
    box = _box("box", 0.0, 0.0, 0.0)
    extrusion = SpatialEntry(
        geometry_id="extrusion",
        geometry=ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (2.0, 0.0), (0.0, 2.0)),
            height_m=2.0,
            transform=Transform3D(translation=Vec3(x_m=4.0, y_m=0.0, z_m=0.0)),
        ),
    )
    mesh_reference = SpatialEntry(
        geometry_id="mesh-reference",
        geometry=TriangleMeshReference(
            mesh_id="fixture-mesh",
            local_bounds=Bounds3D(
                minimum=Vec3(x_m=-1.0, y_m=-1.0, z_m=-1.0),
                maximum=Vec3(x_m=1.0, y_m=1.0, z_m=1.0),
            ),
            transform=Transform3D(translation=Vec3(x_m=8.0, y_m=0.0, z_m=0.0)),
        ),
    )
    mesh = SpatialEntry(
        geometry_id="triangle-mesh",
        geometry=TriangleMeshGeometry(
            vertices=(
                Vec3(x_m=-1.0, y_m=-1.0, z_m=-1.0),
                Vec3(x_m=1.0, y_m=-1.0, z_m=-1.0),
                Vec3(x_m=0.0, y_m=1.0, z_m=-1.0),
                Vec3(x_m=0.0, y_m=0.0, z_m=1.0),
            ),
            faces=((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)),
            transform=Transform3D(translation=Vec3(x_m=12.0, y_m=0.0, z_m=0.0)),
        ),
    )
    height_field = SpatialEntry(
        geometry_id="height-field",
        geometry=HeightFieldReference(terrain_id="fixture-terrain"),
    )
    index = SpatialIndex((box, extrusion, mesh_reference, mesh, height_field))

    assert (
        index.query("box", "extrusion").classification
        is QueryClassification.CONSERVATIVE
    )
    assert (
        index.query("mesh-reference", "triangle-mesh").classification
        is QueryClassification.CONSERVATIVE
    )
    height_field_pair = index.query("box", "height-field")
    assert height_field_pair.classification is QueryClassification.UNSUPPORTED
    assert height_field_pair.reason == "HEIGHT_FIELD_PAIR_QUERY_UNSUPPORTED"
    assert (
        index.contains_point(
            "mesh-reference", Vec3(x_m=8.0, y_m=0.0, z_m=0.0)
        ).classification
        is QueryClassification.CONSERVATIVE
    )
    assert (
        index.raycast(
            "triangle-mesh",
            Vec3(x_m=8.0, y_m=0.0, z_m=0.0),
            Vec3(x_m=1.0, y_m=0.0, z_m=0.0),
        ).classification
        is QueryClassification.CONSERVATIVE
    )
    assert (
        index.contains_point(
            "height-field", Vec3(x_m=0.0, y_m=0.0, z_m=0.0)
        ).classification
        is QueryClassification.UNSUPPORTED
    )
    assert (
        index.raycast(
            "height-field",
            Vec3(x_m=0.0, y_m=0.0, z_m=1.0),
            Vec3(x_m=0.0, y_m=0.0, z_m=-1.0),
        ).classification
        is QueryClassification.UNSUPPORTED
    )
    assert (
        index.visible_from(
            Vec3(x_m=0.0, y_m=0.0, z_m=1.0), Vec3(x_m=0.0, y_m=0.0, z_m=-1.0)
        ).classification
        is QueryClassification.UNSUPPORTED
    )
    assert (
        index.support_at("height-field", Vec3(x_m=0.0, y_m=0.0, z_m=0.0)).classification
        is QueryClassification.UNSUPPORTED
    )
