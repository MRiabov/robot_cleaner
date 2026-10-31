"""Simulator-neutral P1 fixture geometry and its digest.

The fixture proves the shared geometry contract without importing a simulator,
so the rendering path and the OpenUSD exporter can describe the same shapes the
backend compiles. The Genesis-only rendering of the fixture stays in the
backend package.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from typing import Mapping

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Transform3D,
    Vec3,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    SceneGeometry,
    TriangleMeshReference,
)

P1_NATIVE_TERRAIN_SEMANTIC_ID = "fixture.terrain"


@dataclass(frozen=True)
class P1NativeTerrainSpec:
    """The native Genesis terrain input that completes the P1 fixture."""

    semantic_id: str
    height_field: tuple[tuple[int, ...], ...]
    horizontal_scale_m: float
    vertical_scale_m: float
    position_m: Vec3


def p1_native_terrain_spec() -> P1NativeTerrainSpec:
    """Return the deterministic native terrain input shared by P1 evidence paths."""
    return P1NativeTerrainSpec(
        semantic_id=P1_NATIVE_TERRAIN_SEMANTIC_ID,
        height_field=tuple((0,) * 8 for _ in range(8)),
        horizontal_scale_m=1.5,
        vertical_scale_m=0.1,
        position_m=Vec3(x_m=-5.25, y_m=-5.25, z_m=0.0),
    )


def p1_native_terrain_digest() -> str:
    """Return the stable digest for the native P1 terrain input."""
    terrain = p1_native_terrain_spec()
    return sha256(
        dumps(
            {
                "semantic_id": terrain.semantic_id,
                "height_field": terrain.height_field,
                "horizontal_scale_m": terrain.horizontal_scale_m,
                "vertical_scale_m": terrain.vertical_scale_m,
                "position_m": terrain.position_m.model_dump(mode="json"),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def p1_fixture_geometry() -> dict[str, SceneGeometry]:
    """Return deterministic nested, pitched, polygon, terrain-adjacent mesh forms."""
    parent = Transform3D(translation=Vec3(x_m=0.0, y_m=0.0, z_m=1.0), yaw_deg=20.0)
    return {
        "fixture.nested-parent": OrientedBox(
            size_x_m=3.0, size_y_m=2.0, size_z_m=2.0, transform=parent
        ),
        "fixture.nested-child": OrientedBox(
            size_x_m=1.0,
            size_y_m=0.8,
            size_z_m=0.6,
            transform=parent.compose(
                Transform3D(
                    translation=Vec3(x_m=0.7, y_m=0.0, z_m=1.2),
                    roll_deg=15.0,
                    pitch_deg=-25.0,
                )
            ),
        ),
        "fixture.pitched-member": OrientedBox(
            size_x_m=3.4,
            size_y_m=1.0,
            size_z_m=0.25,
            transform=Transform3D(
                translation=Vec3(x_m=-3.0, y_m=1.0, z_m=2.0), pitch_deg=32.0
            ),
        ),
        "fixture.extruded-gable": ExtrudedPolygon(
            vertices_xy_m=((0.0, 0.0), (1.4, 0.0), (0.7, 1.1)),
            height_m=1.6,
            transform=Transform3D(translation=Vec3(x_m=-3.0, y_m=-2.0, z_m=0.8)),
        ),
        "fixture.imported-mesh": TriangleMeshReference(
            mesh_id="fixture-imported-mesh-v1",
            local_bounds=Bounds3D(
                minimum=Vec3(x_m=-0.8, y_m=-0.5, z_m=0.0),
                maximum=Vec3(x_m=0.8, y_m=0.5, z_m=1.4),
            ),
            transform=Transform3D(
                translation=Vec3(x_m=3.0, y_m=0.0, z_m=0.0), yaw_deg=-25.0
            ),
        ),
    }


def p1_fixture_geometry_digest(
    geometry: Mapping[str, SceneGeometry] | None = None,
) -> str:
    """Digest all P1 fixture geometry inputs, including native terrain."""
    fixture_geometry = p1_fixture_geometry() if geometry is None else geometry
    return sha256(
        dumps(
            {
                "native_terrain_digest": p1_native_terrain_digest(),
                "scene_geometry": {
                    semantic_id: item.model_dump(mode="json")
                    for semantic_id, item in fixture_geometry.items()
                },
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
