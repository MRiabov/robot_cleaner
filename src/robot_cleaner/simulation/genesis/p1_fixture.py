"""Small real-Genesis fixture proving the shared M8 P1 geometry contract."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.domain.scene_geometry import (
    Bounds3D,
    ExtrudedPolygon,
    OrientedBox,
    SceneGeometry,
    Transform3D,
    TriangleMeshReference,
    Vec3,
    world_bounds,
)
from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
)


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, segmentation: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(GenesisSceneProtocol, Protocol):
    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
        far: float,
    ) -> _Camera: ...


class _FixtureEntity(Protocol):
    name: str

    def get_AABB(self) -> Any: ...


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


def render_p1_fixture(output_dir: Path) -> Path:
    """Materialize shared P1 geometry in Genesis and write render plus evidence manifest."""
    geometry = p1_fixture_geometry()
    gs = get_genesis_module(seed=20260712)
    scene = cast(
        _Scene,
        gs.Scene(
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            show_viewer=False,
            vis_options=gs.options.VisOptions(
                background_color=(0.72, 0.82, 0.92),
                ambient_light=(0.6, 0.6, 0.6),
                shadow=True,
                plane_reflection=False,
            ),
        ),
    )
    camera = scene.add_camera(
        res=(960, 720),
        pos=(10.0, -12.0, 8.0),
        lookat=(0.0, 0.0, 1.0),
        up=(0.0, 0.0, 1.0),
        fov=48.0,
        GUI=False,
        far=100.0,
    )
    try:
        terrain_entity = cast(
            _FixtureEntity,
            scene.add_entity(
                gs.morphs.Terrain(
                    height_field=np.zeros((8, 8), dtype=np.int16),
                    horizontal_scale=1.5,
                    vertical_scale=0.1,
                    pos=(-5.25, -5.25, 0.0),
                ),
                surface=gs.surfaces.Default(color=(0.2, 0.42, 0.16)),
                name="fixture.terrain",
            ),
        )
        entities: dict[str, _FixtureEntity] = {}
        for index, (semantic_id, item) in enumerate(geometry.items()):
            entities[semantic_id] = cast(
                _FixtureEntity,
                scene.add_entity(
                    _morph(gs, item),
                    surface=gs.surfaces.Default(
                        color=((0.28 + index * 0.1) % 0.8, 0.45, 0.62),
                        double_sided=True,
                    ),
                    name=semantic_id,
                ),
            )
        scene.build()
        runtime_bounds, runtime_aabb_max_error_m = _validate_runtime_entities(
            terrain_entity, entities, geometry
        )
        rgb, visible_entity_count, render_attempts = _render_complete_fixture_frame(
            camera, expected_entity_count=len(geometry) + 1
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        image_path = output_dir / "p1-fixture.png"
        Image.fromarray(np.asarray(rgb)).save(image_path)
        manifest_path = output_dir / "p1-fixture-manifest.json"
        manifest_path.write_text(
            dumps(
                {
                    "fixture_revision": "m8-p1-fixture-v2",
                    "semantic_ids": ("fixture.terrain", *geometry),
                    "bounds": {
                        identifier: _fixture_bounds(item).model_dump(mode="json")
                        for identifier, item in geometry.items()
                    },
                    "runtime_bounds": runtime_bounds,
                    "runtime_aabb_max_error_m": runtime_aabb_max_error_m,
                    "image_sha256": sha256(image_path.read_bytes()).hexdigest(),
                    "render_attempts": render_attempts,
                    "visible_entity_count": visible_entity_count,
                },
                sort_keys=True,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return manifest_path
    finally:
        scene.destroy()


def _validate_runtime_entities(
    terrain_entity: _FixtureEntity,
    entities: dict[str, _FixtureEntity],
    geometry: dict[str, SceneGeometry],
) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, float]]:
    """Fail if Genesis changes a compiled fixture ID or world-space bounds."""
    if terrain_entity.name != "fixture.terrain":
        raise RuntimeError("Genesis P1 fixture terrain semantic ID changed")
    runtime_bounds: dict[str, dict[str, dict[str, float]]] = {}
    errors: dict[str, float] = {}
    for semantic_id, item in geometry.items():
        entity = entities[semantic_id]
        if entity.name != semantic_id:
            raise RuntimeError(f"Genesis P1 fixture semantic ID changed: {semantic_id}")
        expected = _fixture_bounds(item)
        actual = np.asarray(entity.get_AABB().cpu().numpy(), dtype=float)
        expected_array = np.asarray(
            [
                [expected.minimum.x_m, expected.minimum.y_m, expected.minimum.z_m],
                [expected.maximum.x_m, expected.maximum.y_m, expected.maximum.z_m],
            ]
        )
        if actual.shape != (2, 3):
            raise RuntimeError(
                f"Genesis P1 fixture AABB has invalid shape: {semantic_id}"
            )
        maximum_error_m = float(np.max(np.abs(actual - expected_array)))
        if maximum_error_m > 1.0e-6:
            raise RuntimeError(
                f"Genesis P1 fixture AABB mismatch: {semantic_id}: {maximum_error_m}"
            )
        runtime_bounds[semantic_id] = {
            "minimum": dict(zip(("x_m", "y_m", "z_m"), actual[0], strict=True)),
            "maximum": dict(zip(("x_m", "y_m", "z_m"), actual[1], strict=True)),
        }
        errors[semantic_id] = maximum_error_m
    return runtime_bounds, errors


def _render_complete_fixture_frame(
    camera: _Camera, *, expected_entity_count: int
) -> tuple[np.ndarray[Any, Any], int, int]:
    """Wait a bounded number of camera frames for every runtime entity to appear."""
    attempt = 0
    visible_entity_count = 0
    for attempt in range(1, 9):
        rgb, _, segmentation, _ = camera.render(
            rgb=True, segmentation=True, force_render=True
        )
        if rgb is None or segmentation is None:
            raise RuntimeError("Genesis P1 fixture camera did not return RGB and IDs")
        labels = np.asarray(segmentation)
        visible_entity_count = len(np.unique(labels)) - 1
        if visible_entity_count >= expected_entity_count:
            return np.asarray(rgb), visible_entity_count, attempt
    raise RuntimeError(
        "Genesis P1 fixture camera did not show every runtime entity "
        f"after {attempt} frames; visible={visible_entity_count}, "
        f"expected={expected_entity_count}"
    )


def _morph(gs: Any, geometry: SceneGeometry) -> object:
    if isinstance(geometry, OrientedBox):
        return gs.morphs.Box(
            pos=_position(geometry.transform),
            size=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
            euler=(
                geometry.transform.roll_deg,
                geometry.transform.pitch_deg,
                geometry.transform.yaw_deg,
            ),
            fixed=True,
            collision=True,
        )
    if isinstance(geometry, (ExtrudedPolygon, TriangleMeshReference)):
        return gs.morphs.Mesh(
            file=str(_mesh_path(geometry)),
            fixed=True,
            collision=True,
        )
    raise ValueError("P1 fixture does not materialize height-field references")


def _mesh_path(geometry: ExtrudedPolygon | TriangleMeshReference) -> Path:
    digest = sha256(
        ("p1-fixture-mesh-v3:" + geometry.model_dump_json()).encode()
    ).hexdigest()[:16]
    path = Path(gettempdir()) / "robot-cleaner" / "m8-p1-fixture" / f"{digest}.obj"
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(geometry, ExtrudedPolygon):
        base = geometry.vertices_xy_m
        half = geometry.height_m / 2.0
        vertices = [*((x, y, -half) for x, y in base), *((x, y, half) for x, y in base)]
        faces = (
            "f 1 2 3",
            "f 4 6 5",
            "f 1 4 5",
            "f 1 5 2",
            "f 2 5 6",
            "f 2 6 3",
            "f 3 6 4",
            "f 3 4 1",
        )
    else:
        bounds = geometry.local_bounds
        vertices = [
            (x, y, z)
            for x in (bounds.minimum.x_m, bounds.maximum.x_m)
            for y in (bounds.minimum.y_m, bounds.maximum.y_m)
            for z in (bounds.minimum.z_m, bounds.maximum.z_m)
        ]
        faces = (
            "f 1 5 7 3",
            "f 2 4 8 6",
            "f 1 2 6 5",
            "f 3 7 8 4",
            "f 1 3 4 2",
            "f 5 6 8 7",
        )
    path.write_text(
        "\n".join(
            [
                *(
                    f"v {point.x_m} {point.y_m} {point.z_m}"
                    for point in (
                        geometry.transform.apply(Vec3(x_m=x, y_m=y, z_m=z))
                        for x, y, z in vertices
                    )
                ),
                *faces,
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _position(transform: Transform3D) -> tuple[float, float, float]:
    return (
        transform.translation.x_m,
        transform.translation.y_m,
        transform.translation.z_m,
    )


def _fixture_bounds(geometry: SceneGeometry) -> Bounds3D:
    bounds = world_bounds(geometry)
    if bounds is None:
        raise ValueError("P1 fixture geometry must have finite bounds")
    return bounds
