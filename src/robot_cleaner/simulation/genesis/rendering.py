"""Headless reference rendering for the checked-in Genesis robot model."""

from pathlib import Path
from typing import Protocol, cast

from PIL import Image

from robot_cleaner.simulation.genesis.environment import (
    GenesisEntityProtocol,
    GenesisSceneProtocol,
    get_genesis_module,
    robot_description_path,
)


class _ImageArray(Protocol):
    @property
    def __array_interface__(self) -> dict[str, object]: ...


class _RenderCamera(Protocol):
    def attach(self, rigid_link: object, offset_T: object) -> None: ...

    def move_to_attach(self) -> None: ...

    def render(
        self,
        *,
        rgb: bool = True,
        depth: bool = False,
        segmentation: bool = False,
        normal: bool = False,
        force_render: bool = False,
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
    ) -> _RenderCamera: ...


def render_robot_preview(
    output_path: Path,
    *,
    seed: int = 0,
    resolution: tuple[int, int] = (1200, 900),
    camera_position: tuple[float, float, float] = (3.8, -3.8, 2.6),
    camera_lookat: tuple[float, float, float] = (0.0, 0.0, 1.4),
    show_model_cameras: bool = False,
    mounted_camera_output_dir: Path | None = None,
) -> Path:
    """Render the actual URDF from a fixed three-quarter reference camera."""
    if seed < 0:
        raise ValueError("render seed must be non-negative")
    if resolution[0] <= 0 or resolution[1] <= 0:
        raise ValueError("render resolution must be positive")

    gs = get_genesis_module(seed)
    scene = cast(
        _RenderScene,
        gs.Scene(
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.55, 0.55, 0.55),
                shadow=True,
                plane_reflection=False,
                show_cameras=show_model_cameras,
            ),
            show_viewer=False,
        ),
    )
    scene.add_entity(gs.morphs.Plane())
    robot = scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(0.0, 0.0, 0.2),
            fixed=True,
            merge_fixed_links=False,
        )
    )
    camera = scene.add_camera(
        res=resolution,
        pos=camera_position,
        lookat=camera_lookat,
        up=(0.0, 0.0, 1.0),
        fov=42.0,
        GUI=False,
    )
    mounted_cameras = (
        _add_mounted_cameras(scene)
        if show_model_cameras or mounted_camera_output_dir is not None
        else {}
    )

    try:
        scene.build()
        _pose_robot(robot)
        scene.step()
        _attach_mounted_cameras(robot, mounted_cameras)
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis camera did not return an RGB image")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(cast(_ImageArray, rgb)).save(output_path)
        if mounted_camera_output_dir is not None:
            _write_mounted_camera_views(mounted_cameras, mounted_camera_output_dir)
    finally:
        scene.destroy()
    return output_path


def _add_mounted_cameras(scene: _RenderScene) -> dict[str, _RenderCamera]:
    cameras: dict[str, _RenderCamera] = {}
    for name in (
        "front_chassis_camera",
        "rear_chassis_camera",
        "elevated_camera",
        "cleaning_head_camera",
    ):
        cameras[name] = scene.add_camera(
            res=(640, 480),
            pos=(0.0, 0.0, 1.0),
            lookat=(1.0, 0.0, 1.0),
            up=(0.0, 0.0, 1.0),
            fov=75.0,
            GUI=False,
        )
    return cameras


def _attach_mounted_cameras(
    robot: GenesisEntityProtocol, cameras: dict[str, _RenderCamera]
) -> None:
    links = {link.name: link for link in robot.links}
    camera_transform = (
        (0.0, 0.0, -1.0, 0.0),
        (-1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )
    for name, camera in cameras.items():
        link = links.get(name)
        if link is None:
            raise ValueError(f"render model missing mounted camera link {name}")
        camera.attach(link, camera_transform)
        camera.move_to_attach()


def _write_mounted_camera_views(
    cameras: dict[str, _RenderCamera], output_dir: Path
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, camera in cameras.items():
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError(f"mounted camera {name} did not return RGB")
        Image.fromarray(cast(_ImageArray, rgb)).save(output_dir / f"{name}.png")


def _pose_robot(robot: GenesisEntityProtocol) -> None:
    targets = {
        "mast_yaw": 0.0,
        "mast_elevation": 0.26,
        "mast_extension": 0.8,
        "stabilizer_left": 0.35,
        "stabilizer_right": 0.35,
        "elevated_camera_extension": 0.2,
    }
    joints = {joint.name: joint for joint in robot.joints}
    indices: list[int] = []
    positions: list[float] = []
    for name, target in targets.items():
        joint = joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"render model missing single-DOF joint {name}")
        indices.extend(joint.dofs_idx_local)
        positions.append(target)
    robot.set_dofs_position(positions, indices, zero_velocity=True)
