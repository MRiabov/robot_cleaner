"""Genesis-only materialization of simulator-neutral procedural scene specifications."""

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image, ImageOps

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    GablePrismGeometry,
    BoxGeometry,
    ResidentialSceneSpec,
)
from robot_cleaner.policy.procedural_environment import SceneValidator
from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
)


_SKY_DOME_TEXTURE = (
    Path(__file__).resolve().parents[4]
    / "assets"
    / "environment"
    / "irish-overcast-sky-dome-v1.png"
)


class _ImageArray(Protocol):
    @property
    def __array_interface__(self) -> dict[str, object]: ...


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _RenderScene(GenesisSceneProtocol, Protocol):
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


@dataclass
class GenesisProceduralScene:
    """Own generated Genesis entities while retaining stable semantic identifiers."""

    specification: ResidentialSceneSpec
    _scene: GenesisSceneProtocol = field(init=False)
    terrain_entity: object = field(init=False)
    semantic_entities: dict[str, object] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        report = SceneValidator().validate(self.specification)
        if not report.valid:
            raise ValueError(f"invalid procedural scene: {report.reasons}")
        gs = get_genesis_module(self.specification.seed)
        self._scene = gs.Scene(
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            show_viewer=False,
        )
        self.terrain_entity = self._scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.asarray(
                    self.specification.terrain.height_samples, dtype=np.int16
                ),
                horizontal_scale=self.specification.terrain.horizontal_scale_m,
                vertical_scale=self.specification.terrain.vertical_scale_m,
                pos=(
                    self.specification.terrain.origin_x_m,
                    self.specification.terrain.origin_y_m,
                    0.0,
                ),
            ),
            surface=gs.surfaces.Default(color=(0.20, 0.42, 0.16)),
            name=self.specification.terrain.semantic_id,
        )
        for item in self.specification.objects:
            geometry = item.geometry
            morph = _morph_for_geometry(gs, geometry, item.interaction_role)
            material = (
                gs.materials.Kinematic()
                if item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                else None
            )
            self.semantic_entities[item.semantic_id] = self._scene.add_entity(
                morph, material=material, name=item.semantic_id
            )
        self._scene.build()

    def step(self) -> None:
        """Advance one owned Genesis step for a materialization smoke test."""
        self._scene.step()

    def close(self) -> None:
        """Release Genesis resources owned by this materialized scene."""
        self._scene.destroy()


def render_procedural_scene(
    specification: ResidentialSceneSpec, output_path: Path
) -> Path:
    """Render a real Genesis perspective view of one generated site specification."""
    report = SceneValidator().validate(specification)
    if not report.valid:
        raise ValueError(f"invalid procedural scene: {report.reasons}")
    gs = get_genesis_module(specification.seed)
    scene = cast(
        _RenderScene,
        gs.Scene(
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.72, 0.82, 0.92),
                ambient_light=(0.6, 0.6, 0.6),
                shadow=True,
                plane_reflection=False,
            ),
            show_viewer=False,
        ),
    )
    camera = scene.add_camera(
        res=(960, 720),
        pos=(19.0, -17.0, 16.0),
        lookat=(6.0, 8.0, 2.0),
        up=(0.0, 0.0, 1.0),
        fov=45.0,
        GUI=False,
        far=100.0,
    )
    try:
        scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.asarray(
                    specification.terrain.height_samples, dtype=np.int16
                ),
                horizontal_scale=specification.terrain.horizontal_scale_m,
                vertical_scale=specification.terrain.vertical_scale_m,
                pos=(
                    specification.terrain.origin_x_m,
                    specification.terrain.origin_y_m,
                    0.0,
                ),
            ),
            surface=gs.surfaces.Default(color=(0.20, 0.42, 0.16)),
            name=specification.terrain.semantic_id,
        )
        for item in specification.objects:
            geometry = item.geometry
            scene.add_entity(
                _morph_for_geometry(gs, geometry, item.interaction_role),
                material=(
                    gs.materials.Kinematic()
                    if item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                    else None
                ),
                surface=gs.surfaces.Default(
                    color=_color(item.kind),
                    opacity=0.55
                    if item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                    else None,
                ),
                name=item.semantic_id,
            )
        scene.build()
        scene.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis camera did not return an RGB image")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(composite_review_panorama(cast(_ImageArray, rgb))).save(
            output_path
        )
    finally:
        scene.destroy()
    return output_path


def composite_review_panorama(rgb: _ImageArray) -> np.ndarray[Any, Any]:
    """Apply the review panorama where Rasterizer emitted its flat background.

    Genesis Rasterizer has no HDRI environment-map contract.  The panorama is
    intentionally post-composited for human visual review only: it cannot
    affect scene lighting, collision geometry, terrain, sensors, or safety.
    """
    if not _SKY_DOME_TEXTURE.is_file():
        raise FileNotFoundError(f"missing review sky texture: {_SKY_DOME_TEXTURE}")
    rendered = np.asarray(rgb).copy()
    with Image.open(_SKY_DOME_TEXTURE) as source:
        panorama = ImageOps.fit(
            source.convert("RGB"),
            (rendered.shape[1], rendered.shape[0]),
            centering=(0.5, 0.35),
        )
    backdrop = np.asarray(panorama)
    background = np.array((184, 209, 235), dtype=np.uint8)
    mask = np.max(np.abs(rendered.astype(np.int16) - background), axis=2) <= 2
    rendered[mask] = backdrop[mask]
    return rendered


def _morph_for_geometry(
    gs: Any,
    geometry: BoxGeometry | GablePrismGeometry,
    interaction_role: InteractionRole,
) -> object:
    """Materialize a neutral box or watertight gable mesh at the Genesis edge."""
    collision = interaction_role is not InteractionRole.KINEMATIC_VISUAL
    if isinstance(geometry, GablePrismGeometry):
        return gs.morphs.Mesh(
            file=str(_gable_mesh_path(geometry)), fixed=True, collision=collision
        )
    box = geometry
    return gs.morphs.Box(
        pos=(box.center_x_m, box.center_y_m, box.center_z_m),
        size=(box.size_x_m, box.size_y_m, box.size_z_m),
        euler=box.euler_deg,
        fixed=True,
        collision=collision,
    )


def _gable_mesh_path(geometry: GablePrismGeometry) -> Path:
    """Write one deterministic low-poly watertight OBJ in the local cache."""
    digest = sha256(geometry.model_dump_json().encode()).hexdigest()[:16]
    path = Path(gettempdir()) / "robot-cleaner" / "gable-meshes" / f"{digest}.obj"
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    left = geometry.center_x_m - geometry.size_x_m / 2.0
    right = geometry.center_x_m + geometry.size_x_m / 2.0
    front = geometry.center_y_m - geometry.size_y_m / 2.0
    rear = geometry.center_y_m + geometry.size_y_m / 2.0
    eaves = geometry.center_z_m - geometry.size_z_m / 2.0
    ridge = geometry.center_z_m + geometry.size_z_m / 2.0
    vertices = (
        (left, front, eaves),
        (right, front, eaves),
        (geometry.center_x_m, front, ridge),
        (left, rear, eaves),
        (right, rear, eaves),
        (geometry.center_x_m, rear, ridge),
    )
    faces = ((1, 2, 3), (4, 6, 5), (1, 4, 5, 2), (1, 3, 6, 4), (2, 5, 6, 3))
    lines = [
        *(f"v {x} {y} {z}" for x, y, z in vertices),
        *("f " + " ".join(map(str, face)) for face in faces),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _color(kind: object) -> tuple[float, float, float]:
    colors = {
        "HOUSE": (0.68, 0.42, 0.24),
        "FACADE": (0.75, 0.55, 0.35),
        "ROOF": (0.15, 0.18, 0.22),
        "ROOF_RIDGE": (0.10, 0.11, 0.13),
        "ROOF_FASCIA": (0.34, 0.24, 0.16),
        "ROOF_SOFFIT": (0.82, 0.78, 0.68),
        "GABLE": (0.62, 0.32, 0.18),
        "WINDOW_FRAME": (0.92, 0.92, 0.88),
        "WINDOW_SILL": (0.60, 0.58, 0.52),
        "BAY": (0.65, 0.41, 0.24),
        "PORCH": (0.46, 0.44, 0.39),
        "CHIMNEY": (0.45, 0.20, 0.12),
        "GUTTER": (0.18, 0.20, 0.22),
        "DOWNPIPE": (0.18, 0.20, 0.22),
        "TERRAIN": (0.40, 0.34, 0.23),
        "PANE": (0.15, 0.65, 0.9),
        "DRIVEWAY": (0.38, 0.38, 0.38),
        "PATH": (0.65, 0.62, 0.55),
        "LAWN": (0.18, 0.55, 0.2),
        "TREE_TRUNK": (0.26, 0.13, 0.06),
        "TREE_CANOPY": (0.08, 0.38, 0.12),
        "VEHICLE": (0.65, 0.06, 0.05),
        "HEDGE": (0.08, 0.32, 0.10),
        "SHRUB": (0.16, 0.45, 0.16),
        "RAILING": (0.12, 0.14, 0.16),
        "OVERHEAD_WIRE": (0.08, 0.08, 0.08),
        "PLANTER": (0.40, 0.26, 0.14),
        "BICYCLE": (0.16, 0.18, 0.20),
        "BIN": (0.14, 0.18, 0.16),
        "CANOPY": (0.22, 0.24, 0.26),
        "ROAD": (0.12, 0.14, 0.16),
        "FOOTPATH": (0.65, 0.62, 0.55),
    }
    return colors.get(getattr(kind, "value", ""), (0.55, 0.40, 0.65))
