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
        self, *, rgb: bool, force_render: bool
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
        scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.zeros((8, 8), dtype=np.int16),
                horizontal_scale=1.5,
                vertical_scale=0.1,
                pos=(-5.25, -5.25, 0.0),
            ),
            surface=gs.surfaces.Default(color=(0.2, 0.42, 0.16)),
            name="fixture.terrain",
        )
        for index, (semantic_id, item) in enumerate(geometry.items()):
            scene.add_entity(
                _morph(gs, item),
                surface=gs.surfaces.Default(
                    color=((0.28 + index * 0.1) % 0.8, 0.45, 0.62)
                ),
                name=semantic_id,
            )
        scene.build()
        scene.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis P1 fixture camera did not return RGB")
        output_dir.mkdir(parents=True, exist_ok=True)
        image_path = output_dir / "p1-fixture.png"
        Image.fromarray(np.asarray(rgb)).save(image_path)
        manifest_path = output_dir / "p1-fixture-manifest.json"
        manifest_path.write_text(
            dumps(
                {
                    "fixture_revision": "m8-p1-fixture-v1",
                    "semantic_ids": ("fixture.terrain", *geometry),
                    "bounds": {
                        identifier: _fixture_bounds(item).model_dump(mode="json")
                        for identifier, item in geometry.items()
                    },
                    "image_sha256": sha256(image_path.read_bytes()).hexdigest(),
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
