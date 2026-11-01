"""Selection-aware robot assembly for the ordinary Genesis scene atlas."""

from dataclasses import dataclass, field
from typing import Any

from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    robot_description_path,
    single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    GENESIS_CONTROL_TIME_STEP_S,
    GENESIS_SOLVER_SUBSTEPS,
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.types import GenesisRobotEntityMode

_ROBOT_POSITION_M = (0.0, 0.0, 0.155)
_GROUND_POSITION_M = (0.0, 0.0, -0.01)
_GROUND_SIZE_M = (20.0, 20.0, 0.02)
_PANE_POSITION_M = (1.8, 0.0, 1.2)
# Ordinary CI proves coarse collision participation and articulated behavior;
# policy qualification and review actuator commands keep authored collision fidelity.
_CI_RIGID_SDF_RESOLUTION = 16
_CI_ROBOT_LINKS_TO_KEEP = (
    "cleaning_head",
    "front_chassis_camera",
    "rear_chassis_camera",
    "elevated_camera",
    "cleaning_head_camera",
    "stabilizer_left_foot",
    "stabilizer_right_foot",
)
_CAMERAS = (
    ((3.2, -3.2, 2.4), (0.0, 0.0, 1.0), 42.0),
    ((-1.8, -2.2, 1.2), (-0.10, 0.0, 0.38), 35.0),
    ((1.3, 0.0, 0.28), (0.0, 0.0, 0.08), 38.0),
)


def prepare_robot_atlas(mode: GenesisRobotEntityMode) -> None:
    """Contribute exactly one selected robot representation to the atlas."""
    gs = get_genesis_module(17)
    scene = create_genesis_scene(
        gs,
        sim_options=gs.options.SimOptions(
            dt=GENESIS_CONTROL_TIME_STEP_S,
            substeps=GENESIS_SOLVER_SUBSTEPS,
            gravity=(0.0, 0.0, -9.81),
        ),
        vis_options=gs.options.VisOptions(
            background_color=(0.82, 0.88, 0.94),
            ambient_light=(0.60, 0.60, 0.60),
            shadow=False,
            plane_reflection=False,
        ),
        show_viewer=False,
    )
    visual_only = mode is GenesisRobotEntityMode.KINEMATIC_VISUAL
    material = (
        gs.materials.Kinematic()
        if visual_only
        else gs.materials.Rigid(
            sdf_min_res=_CI_RIGID_SDF_RESOLUTION,
            sdf_max_res=_CI_RIGID_SDF_RESOLUTION,
        )
    )
    scene.add_entity(
        gs.morphs.Box(
            pos=_GROUND_POSITION_M,
            size=_GROUND_SIZE_M,
            fixed=True,
            collision=not visual_only,
        ),
        material=material,
        surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
        name="ground",
    )
    if not visual_only:
        scene.add_entity(
            gs.morphs.URDF(
                file=str(single_pane_description_path()),
                pos=_PANE_POSITION_M,
                fixed=True,
                merge_fixed_links=True,
                collision=False,
            ),
            material=gs.materials.Kinematic(),
            name="single_pane",
        )
    scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=_ROBOT_POSITION_M,
            fixed=visual_only,
            merge_fixed_links=True,
            links_to_keep=_CI_ROBOT_LINKS_TO_KEEP,
            collision=not visual_only,
        ),
        material=material,
        name="p0_robot",
    )
    for position, lookat, fov in _CAMERAS:
        scene.add_camera(
            res=(960, 720),
            pos=position,
            lookat=lookat,
            up=(0.0, 0.0, 1.0),
            fov=fov,
            GUI=False,
        )
    build_genesis_scene(scene)


@dataclass
class GenesisRobotPreview:
    """Render-only adapter replaying the selected kinematic robot slot."""

    seed: int = 17
    camera_resolution: tuple[int, int] = (360, 480)
    _scene: Any = field(init=False)
    _camera: Any = field(init=False)

    def __post_init__(self) -> None:
        gs = get_genesis_module(self.seed)
        self._scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.60, 0.60, 0.60),
                shadow=False,
                plane_reflection=False,
            ),
            show_viewer=False,
        )
        material = gs.materials.Kinematic()
        self._scene.add_entity(
            gs.morphs.Box(
                pos=_GROUND_POSITION_M,
                size=_GROUND_SIZE_M,
                fixed=True,
                collision=False,
            ),
            material=material,
            surface=gs.surfaces.Rough(color=(0.34, 0.40, 0.47)),
            name="ground",
        )
        self._scene.add_entity(
            gs.morphs.URDF(
                file=str(robot_description_path()),
                pos=_ROBOT_POSITION_M,
                fixed=True,
                merge_fixed_links=False,
                collision=False,
            ),
            material=material,
            name="p0_robot",
        )
        self._camera = self._scene.add_camera(
            res=self.camera_resolution,
            pos=_CAMERAS[0][0],
            lookat=_CAMERAS[0][1],
            up=(0.0, 0.0, 1.0),
            fov=_CAMERAS[0][2],
            GUI=False,
        )
        build_genesis_scene(self._scene)

    def render_rgb(self) -> object:
        """Render RGB through the shared atlas camera."""
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("GENESIS_ROBOT_PREVIEW_RGB_MISSING")
        return rgb

    def close(self) -> None:
        """Release only the episode replay adapter; the atlas owns scene teardown."""
        self._scene.destroy()
