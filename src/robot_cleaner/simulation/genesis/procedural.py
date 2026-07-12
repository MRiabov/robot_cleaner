"""Genesis-only materialization of simulator-neutral procedural scene specifications."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, cast

import numpy as np
from PIL import Image

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    ResidentialSceneSpec,
)
from robot_cleaner.policy.procedural_environment import SceneValidator
from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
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
            morph = gs.morphs.Box(
                pos=(geometry.center_x_m, geometry.center_y_m, geometry.center_z_m),
                size=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
                euler=geometry.euler_deg,
                fixed=True,
                collision=item.interaction_role is not InteractionRole.KINEMATIC_VISUAL,
            )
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
                gs.morphs.Box(
                    pos=(geometry.center_x_m, geometry.center_y_m, geometry.center_z_m),
                    size=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
                    euler=geometry.euler_deg,
                    fixed=True,
                    collision=item.interaction_role
                    is not InteractionRole.KINEMATIC_VISUAL,
                ),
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
        Image.fromarray(cast(_ImageArray, rgb)).save(output_path)
    finally:
        scene.destroy()
    return output_path


def _color(kind: object) -> tuple[float, float, float]:
    colors = {
        "HOUSE": (0.68, 0.42, 0.24),
        "FACADE": (0.75, 0.55, 0.35),
        "ROOF": (0.15, 0.18, 0.22),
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
        "ROAD": (0.12, 0.14, 0.16),
        "FOOTPATH": (0.65, 0.62, 0.55),
    }
    return colors.get(getattr(kind, "value", ""), (0.55, 0.40, 0.65))
