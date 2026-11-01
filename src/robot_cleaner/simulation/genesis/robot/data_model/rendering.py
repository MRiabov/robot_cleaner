"""Headless reference rendering for the checked-in Genesis mechanism description."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol, cast
from xml.etree import ElementTree

from PIL import Image, ImageDraw, ImageFilter
from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.genesis.runtime.adapter import (
    MAST_EXTENSION_JOINTS,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import (
    GenesisEntityProtocol,
    GenesisSceneProtocol,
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
        colorize_seg: bool = False,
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


@dataclass(frozen=True)
class RobotReviewCamera:
    """One fixed-seed camera in the R1 visual-review portfolio."""

    name: str
    position: tuple[float, float, float]
    lookat: tuple[float, float, float]
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)
    fov: float = 35.0


class RobotReviewManifest(BaseModel):
    """Reproducible claim limits and inputs for one R1 review render."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    preview_mode: str
    claim_limits: str
    seed: int
    timestep_s: float
    genesis_revision: str
    robot_description_sha256: str
    robot_initial_height_m: float
    resolution: tuple[int, int]
    cameras: tuple[RobotReviewCamera, ...]
    poses: dict[str, tuple[tuple[str, float], ...]]
    outputs: tuple[str, ...]


ROBOT_INITIAL_HEIGHT_M = 0.155
NEUTRAL_ROBOT_POSE: tuple[tuple[str, float], ...] = (
    ("mast_yaw", 0.0),
    ("mast_elevation", 0.26),
    ("mast_extension", 0.0),
    ("stabilizer_left", 0.0),
    ("stabilizer_right", 0.0),
    ("elevated_camera_extension", 0.0),
)
ROBOT_REVIEW_POSES: dict[str, tuple[tuple[str, float], ...]] = {
    "minimum": (
        ("mast_yaw", -1.57),
        ("mast_elevation", 0.0),
        ("mast_extension", 0.0),
        ("stabilizer_left", 0.0),
        ("stabilizer_right", 0.0),
        ("elevated_camera_extension", 0.0),
    ),
    "midpoint": (
        ("mast_yaw", 0.0),
        ("mast_elevation", 0.305),
        ("mast_extension", 2.5),
        ("stabilizer_left", 0.15),
        ("stabilizer_right", 0.15),
        ("elevated_camera_extension", 0.125),
    ),
    "maximum": (
        ("mast_yaw", 1.57),
        ("mast_elevation", 0.61),
        ("mast_extension", 5.0),
        ("stabilizer_left", 0.3),
        ("stabilizer_right", 0.3),
        ("elevated_camera_extension", 0.25),
    ),
}
ROBOT_YAW_REVIEW_POSES: dict[str, tuple[tuple[str, float], ...]] = {
    "left": (("mast_yaw", -1.0), *NEUTRAL_ROBOT_POSE[1:]),
    "center": NEUTRAL_ROBOT_POSE,
    "right": (("mast_yaw", 1.0), *NEUTRAL_ROBOT_POSE[1:]),
}
ROBOT_REVIEW_CAMERAS: tuple[RobotReviewCamera, ...] = (
    RobotReviewCamera("front", (3.2, 0.0, 1.1), (0.0, 0.0, 1.05), fov=45.0),
    RobotReviewCamera("rear", (-3.2, 0.0, 1.1), (0.0, 0.0, 1.05), fov=45.0),
    RobotReviewCamera("left", (0.0, 3.2, 1.1), (0.0, 0.0, 1.05), fov=45.0),
    RobotReviewCamera("right", (0.0, -3.2, 1.1), (0.0, 0.0, 1.05), fov=45.0),
    RobotReviewCamera("top", (0.0, 0.0, 4.0), (0.0, 0.0, 0.8), (1.0, 0.0, 0.0)),
    RobotReviewCamera("bottom", (0.0, 0.0, -4.0), (0.0, 0.0, 0.8), (1.0, 0.0, 0.0)),
    RobotReviewCamera("oblique_front_right", (3.2, -3.2, 2.4), (0.0, 0.0, 1.0)),
    RobotReviewCamera("oblique_rear_left", (-3.2, 3.2, 2.4), (0.0, 0.0, 1.0)),
    RobotReviewCamera("chassis_detail", (1.4, -1.4, 0.8), (0.0, 0.0, 0.35), fov=32.0),
    RobotReviewCamera("brush_front", (1.7, 0.0, 2.0), (0.1, 0.0, 1.85), fov=24.0),
    RobotReviewCamera("brush_side", (0.1, -1.5, 1.9), (0.1, 0.0, 1.85), fov=24.0),
    RobotReviewCamera(
        "brush_three_quarter", (1.25, -1.25, 2.35), (0.1, 0.0, 1.85), fov=24.0
    ),
)
ROBOT_ARTICULATION_CAMERAS: tuple[RobotReviewCamera, ...] = (
    RobotReviewCamera(
        "articulation_midpoint", (5.5, -5.5, 4.8), (0.0, 0.0, 2.4), fov=42.0
    ),
    RobotReviewCamera(
        "articulation_maximum", (6.0, -6.0, 5.5), (0.0, 0.0, 3.0), fov=42.0
    ),
)


def render_robot_preview(
    output_path: Path,
    *,
    seed: int = 0,
    resolution: tuple[int, int] = (1200, 900),
    camera_position: tuple[float, float, float] = (3.2, -3.2, 2.4),
    camera_lookat: tuple[float, float, float] = (0.0, 0.0, 1.0),
    show_mounted_cameras: bool = False,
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
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.55, 0.55, 0.55),
                shadow=True,
                plane_reflection=False,
                show_cameras=show_mounted_cameras,
            ),
            show_viewer=False,
        ),
    )
    scene.add_entity(gs.morphs.Plane())
    robot = scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(0.0, 0.0, ROBOT_INITIAL_HEIGHT_M),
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
        if show_mounted_cameras or mounted_camera_output_dir is not None
        else {}
    )

    try:
        build_genesis_scene(scene)
        _pose_robot(robot, NEUTRAL_ROBOT_POSE)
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


def render_robot_review(
    output_dir: Path,
    *,
    seed: int = 41,
    resolution: tuple[int, int] = (720, 720),
) -> Path:
    """Render the fixed-seed R1 geometry portfolio from actual Genesis entities."""
    if seed < 0:
        raise ValueError("render seed must be non-negative")
    if resolution[0] <= 0 or resolution[1] <= 0:
        raise ValueError("render resolution must be positive")

    output_dir.mkdir(parents=True, exist_ok=True)
    gs = get_genesis_module(seed)
    scene = cast(
        _RenderScene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.6, 0.6, 0.6),
                shadow=True,
                plane_reflection=False,
                show_cameras=False,
                segmentation_level="link",
            ),
            show_viewer=False,
        ),
    )
    robot = scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(0.0, 0.0, ROBOT_INITIAL_HEIGHT_M),
            fixed=True,
            merge_fixed_links=False,
        )
    )
    cameras = {
        spec.name: scene.add_camera(
            res=resolution,
            pos=spec.position,
            lookat=spec.lookat,
            up=spec.up,
            fov=spec.fov,
            GUI=False,
        )
        for spec in (*ROBOT_REVIEW_CAMERAS, *ROBOT_ARTICULATION_CAMERAS)
    }
    outputs: list[str] = []

    try:
        build_genesis_scene(scene)
        _pose_robot(robot, NEUTRAL_ROBOT_POSE)
        scene.step()
        for spec in ROBOT_REVIEW_CAMERAS:
            path = output_dir / f"neutral-{spec.name}.png"
            _write_camera_rgb(cameras[spec.name], path)
            outputs.append(path.name)

        diagnostic_camera = cameras["oblique_front_right"]
        _, _, segmentation, normal = diagnostic_camera.render(
            rgb=False,
            segmentation=True,
            colorize_seg=True,
            normal=True,
            force_render=True,
        )
        semantic_path = output_dir / "neutral-link-segmentation.png"
        normal_path = output_dir / "neutral-material-normal.png"
        _write_render_array(segmentation, semantic_path, "link segmentation")
        _write_render_array(normal, normal_path, "material normal")
        outputs.extend((semantic_path.name, normal_path.name))

        edge_path = output_dir / "neutral-edge-pass.png"
        _write_edge_pass(
            output_dir / "neutral-oblique_front_right.png", normal_path, edge_path
        )
        outputs.append(edge_path.name)

        for pose_name, targets in ROBOT_REVIEW_POSES.items():
            _pose_robot(robot, targets)
            scene.step()
            path = output_dir / f"articulation-{pose_name}.png"
            camera_name = (
                "oblique_front_right"
                if pose_name == "minimum"
                else f"articulation_{pose_name}"
            )
            _write_camera_rgb(cameras[camera_name], path)
            outputs.append(path.name)

        yaw_camera = cameras["chassis_detail"]
        for pose_name, targets in ROBOT_YAW_REVIEW_POSES.items():
            _pose_robot(robot, targets)
            scene.step()
            path = output_dir / f"yaw-{pose_name}.png"
            _write_camera_rgb(yaw_camera, path)
            outputs.append(path.name)
    finally:
        scene.destroy()

    with TemporaryDirectory(prefix="robot-cleaner-r1-") as temporary_dir:
        collision_urdf = Path(temporary_dir) / "p0_robot_collision_review.urdf"
        _write_collision_review_urdf(robot_description_path(), collision_urdf)
        collision_path = output_dir / "neutral-collision-only.png"
        _render_collision_review(
            collision_urdf,
            collision_path,
            seed=seed,
            resolution=resolution,
            camera=_camera_spec("oblique_front_right"),
        )
    outputs.append(collision_path.name)

    blended_image_path = output_dir / "neutral-collision-pass.png"
    _blend_collision_pass(
        output_dir / "neutral-oblique_front_right.png",
        collision_path,
        blended_image_path,
    )
    outputs.append(blended_image_path.name)

    contact_sheet_path = output_dir / "contact-sheet.png"
    _write_contact_sheet(output_dir, tuple(outputs), contact_sheet_path)
    outputs.append(contact_sheet_path.name)

    description_path = robot_description_path()
    manifest = RobotReviewManifest(
        preview_mode="full rigid robot fixed for visual review",
        claim_limits=(
            "R1 geometry, attachment, scale, semantic membership, and collision-shape "
            "review only; no R2-R6 dynamics, contact, stability, or policy claim"
        ),
        seed=seed,
        timestep_s=0.01,
        genesis_revision="1.2.2",
        robot_description_sha256=sha256(description_path.read_bytes()).hexdigest(),
        robot_initial_height_m=ROBOT_INITIAL_HEIGHT_M,
        resolution=resolution,
        cameras=(*ROBOT_REVIEW_CAMERAS, *ROBOT_ARTICULATION_CAMERAS),
        poses={
            "neutral": NEUTRAL_ROBOT_POSE,
            **ROBOT_REVIEW_POSES,
            **{
                f"yaw_{pose_name}": targets
                for pose_name, targets in ROBOT_YAW_REVIEW_POSES.items()
            },
        },
        outputs=tuple(outputs),
    )
    manifest_path = output_dir / "camera-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def _write_camera_rgb(camera: _RenderCamera, output_path: Path) -> None:
    rgb, _, _, _ = camera.render(rgb=True, force_render=True)
    _write_render_array(rgb, output_path, "RGB")


def _write_render_array(value: object | None, output_path: Path, label: str) -> None:
    if value is None:
        raise RuntimeError(f"Genesis camera did not return {label}")
    Image.fromarray(cast(_ImageArray, value)).save(output_path)


def _camera_spec(name: str) -> RobotReviewCamera:
    for spec in ROBOT_REVIEW_CAMERAS:
        if spec.name == name:
            return spec
    raise ValueError(f"unknown robot review camera {name}")


def _write_collision_review_urdf(source: Path, destination: Path) -> None:
    """Convert canonical collision elements into review-only visual elements."""
    tree = ElementTree.parse(source)
    root = tree.getroot()
    collision_material = ElementTree.Element("material", {"name": "collision_orange"})
    ElementTree.SubElement(collision_material, "color", {"rgba": "1.0 0.20 0.05 1.0"})
    root.insert(0, collision_material)

    for link in root.findall("link"):
        for visual in tuple(link.findall("visual")):
            link.remove(visual)
        collisions = tuple(link.findall("collision"))
        for collision in collisions:
            visual = deepcopy(collision)
            visual.tag = "visual"
            ElementTree.SubElement(visual, "material", {"name": "collision_orange"})
            link.append(visual)
            link.remove(collision)
    tree.write(destination, encoding="utf-8", xml_declaration=True)


def _render_collision_review(
    collision_urdf: Path,
    output_path: Path,
    *,
    seed: int,
    resolution: tuple[int, int],
    camera: RobotReviewCamera,
) -> None:
    gs = get_genesis_module(seed)
    scene = cast(
        _RenderScene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.6, 0.6, 0.6),
                shadow=True,
                plane_reflection=False,
                show_cameras=False,
            ),
            show_viewer=False,
        ),
    )
    robot = scene.add_entity(
        gs.morphs.URDF(
            file=str(collision_urdf),
            pos=(0.0, 0.0, ROBOT_INITIAL_HEIGHT_M),
            fixed=True,
            merge_fixed_links=False,
        )
    )
    render_camera = scene.add_camera(
        res=resolution,
        pos=camera.position,
        lookat=camera.lookat,
        up=camera.up,
        fov=camera.fov,
        GUI=False,
    )
    try:
        build_genesis_scene(scene)
        _pose_robot(robot, NEUTRAL_ROBOT_POSE)
        scene.step()
        _write_camera_rgb(render_camera, output_path)
    finally:
        scene.destroy()


def _blend_collision_pass(
    neutral_path: Path, collision_path: Path, output_path: Path
) -> None:
    with (
        Image.open(neutral_path) as neutral_image,
        Image.open(collision_path) as collision_image,
    ):
        Image.blend(
            neutral_image.convert("RGB"), collision_image.convert("RGB"), 0.42
        ).save(output_path)


def _write_edge_pass(neutral_path: Path, normal_path: Path, output_path: Path) -> None:
    """Derive a high-contrast geometry-edge diagnostic from the Genesis normal pass."""
    with (
        Image.open(neutral_path) as neutral_image,
        Image.open(normal_path) as normal_image,
    ):
        edges = normal_image.convert("RGB").filter(ImageFilter.FIND_EDGES).convert("L")
        mask = edges.point(lambda value: 255 if value >= 32 else 0)
        blended_image = neutral_image.convert("RGB")
        blended_image.paste(
            Image.new("RGB", blended_image.size, (20, 20, 20)), mask=mask
        )
        blended_image.save(output_path)


def _write_contact_sheet(
    output_dir: Path, outputs: tuple[str, ...], output_path: Path
) -> None:
    source_names = tuple(name for name in outputs if name != output_path.name)
    cell_width = 300
    cell_height = 260
    columns = 4
    rows = (len(source_names) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * cell_width, rows * cell_height), "white")
    draw = ImageDraw.Draw(canvas)
    for index, name in enumerate(source_names):
        with Image.open(output_dir / name) as image:
            thumbnail = image.convert("RGB")
            thumbnail.thumbnail((cell_width - 12, cell_height - 34))
            x = (index % columns) * cell_width + (cell_width - thumbnail.width) // 2
            y = (index // columns) * cell_height + 4
            canvas.paste(thumbnail, (x, y))
            draw.text(
                ((index % columns) * cell_width + 6, y + thumbnail.height + 5),
                name,
                fill="black",
            )
    canvas.save(output_path)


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


def _pose_robot(
    robot: GenesisEntityProtocol, targets: tuple[tuple[str, float], ...]
) -> None:
    joints = {joint.name: joint for joint in robot.joints}
    indices: list[int] = []
    positions: list[float] = []
    for name, target in targets:
        expanded_targets = (
            tuple(
                (tube_name, target / len(MAST_EXTENSION_JOINTS))
                for tube_name in MAST_EXTENSION_JOINTS
            )
            if name == "mast_extension"
            else ((name, target),)
        )
        for joint_name, joint_target in expanded_targets:
            joint = joints.get(joint_name)
            if joint is None or len(joint.dofs_idx_local) != 1:
                raise ValueError(f"render model missing single-DOF joint {joint_name}")
            indices.extend(joint.dofs_idx_local)
            positions.append(joint_target)
    robot.set_dofs_position(positions, indices, zero_velocity=True)
