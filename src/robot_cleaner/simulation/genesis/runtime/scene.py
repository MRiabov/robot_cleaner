"""Materialize the Genesis scene owned by the runtime adapter."""

from dataclasses import dataclass

from robot_cleaner.simulation.genesis.robot.cleaning.runtime import add_runtime_brush
from robot_cleaner.simulation.genesis.runtime.assets import robot_description_path
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import (
    GenesisCameraProtocol,
    GenesisEntityProtocol,
    GenesisSceneProtocol,
    _CameraProtocol,
    _GenesisModule,
)
from robot_cleaner.simulation.genesis.runtime.types import (
    GenesisCameraSpec,
    GenesisStaticBoxAsset,
    GenesisStaticUrdfAsset,
)
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    manual_viewer_options,
)
from robot_cleaner.simulation.robot.brush import BrushCapabilityMode, BrushParameters

# How far the deployed stabiliser feet reach below the chassis spawn height:
# 0.285 m of travel from a mount 0.05 m under the origin, which sits 0.155 m up.
# An elevated support must top out this far below the spawn so the legs rest on
# it exactly as they rest on the ground plate at ground level.
_STABILIZER_REACH_BELOW_SPAWN_M = 0.285 + 0.05 - 0.155


@dataclass(frozen=True)
class GenesisPrebuiltAssembly:
    """One already-built scene transferred into the runtime adapter."""

    scene: GenesisSceneProtocol
    ground: GenesisEntityProtocol
    robot: GenesisEntityProtocol
    time_step_s: float
    solver_substeps: int
    reset_settle_time_s: float
    show_viewer: bool = False
    viewer_presentation_deferred: bool = False


@dataclass(frozen=True)
class GenesisRuntimeSceneConfig:
    """Immutable inputs required to materialize one owned runtime scene."""

    time_step_s: float
    solver_substeps: int
    static_urdf_assets: tuple[GenesisStaticUrdfAsset, ...]
    static_box_assets: tuple[GenesisStaticBoxAsset, ...]
    camera_resolution: tuple[int, int] | None
    camera_spec: GenesisCameraSpec | None
    brush_capability_mode: BrushCapabilityMode
    brush_parameters: BrushParameters
    include_r4_contact_fixture: bool
    render_review_frames: bool
    show_viewer: bool
    manual_viewer_controls: bool
    # Signed shift of the chassis toward the facade, paired with `base_lift_m`.
    # Both must match the cleaning mapping's pivot: applying one here and not the
    # other leaves the physical robot and the commanded head in different places,
    # which surfaces as a huge first motion step rather than as an obvious error.
    base_approach_m: float = 0.0
    # Height added under the chassis, representing an elevated or scissor base.
    # Zero keeps the ground-standing machine. A raised base is the only measured
    # way to clean above a protruding sill: the boom shaft, not the brush, is what
    # clips the sill shelf, and probing the clearance gate puts the threshold at a
    # 2.0 m lift for the upper-storey window. The mapping's mast pivot must be
    # raised by the same amount or the commanded head and the physical mast
    # disagree.
    base_lift_m: float = 0.0


@dataclass(frozen=True)
class GenesisBuiltRuntimeScene:
    """Entities and cameras returned after the owned scene is built."""

    scene: GenesisSceneProtocol
    ground: GenesisEntityProtocol
    robot: GenesisEntityProtocol
    brush_entity: object | None
    camera: GenesisCameraProtocol | None
    review_cameras: dict[str, _CameraProtocol]


def build_runtime_scene(
    genesis: _GenesisModule, config: GenesisRuntimeSceneConfig
) -> GenesisBuiltRuntimeScene:
    """Build one complete runtime scene without binding command behavior."""
    scene = create_genesis_scene(
        genesis,
        sim_options=genesis.options.SimOptions(
            dt=config.time_step_s,
            substeps=config.solver_substeps,
            gravity=(0.0, 0.0, -9.81),
        ),
        rigid_options=genesis.options.RigidOptions(
            enable_collision=True,
            enable_self_collision=False,
            **(
                {}
                if config.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
                else {"integrator": genesis.integrator.implicitfast}
            ),
        ),
        pbd_options=(
            genesis.options.PBDOptions(
                dt=config.time_step_s / config.solver_substeps,
                gravity=(0.0, 0.0, -9.81),
                particle_size=config.brush_parameters.particle_size_m,
                max_stretch_solver_iterations=config.brush_parameters.stretch_iterations,
                max_bending_solver_iterations=config.brush_parameters.bending_iterations,
                max_volume_solver_iterations=config.brush_parameters.volume_iterations,
                lower_bound=(-20.0, -20.0, 0.0),
                upper_bound=(20.0, 20.0, 12.0),
            )
            if config.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
            else None
        ),
        vis_options=genesis.options.VisOptions(
            background_color=(0.82, 0.88, 0.94),
            ambient_light=(0.60, 0.60, 0.60),
            shadow=False,
            plane_reflection=False,
        ),
        viewer_options=(
            genesis.options.ViewerOptions(**manual_viewer_options())
            if config.manual_viewer_controls
            else None
        ),
        show_viewer=config.show_viewer,
    )
    ground = scene.add_entity(
        genesis.morphs.Box(
            pos=(0.0, 0.0, -0.01),
            size=(20.0, 20.0, 0.02),
            fixed=True,
            collision=True,
        ),
        surface=genesis.surfaces.Rough(color=(0.34, 0.40, 0.47)),
        name="ground",
    )
    for asset in config.static_urdf_assets:
        scene.add_entity(
            genesis.morphs.URDF(
                file=str(asset.path),
                pos=asset.position_m,
                fixed=True,
                merge_fixed_links=True,
                collision=asset.collision,
            ),
            material=None if asset.collision else genesis.materials.Kinematic(),
            name=asset.name,
        )
    for asset in config.static_box_assets:
        scene.add_entity(
            genesis.morphs.Box(
                pos=asset.center_m,
                size=asset.size_m,
                euler=asset.euler_deg,
                fixed=True,
                collision=asset.collision,
            ),
            material=None if asset.collision else genesis.materials.Kinematic(),
            surface=genesis.surfaces.Default(
                color=asset.colour,
                opacity=asset.opacity,
                double_sided=asset.opacity is not None,
            ),
            name=asset.name,
        )
    if config.base_lift_m > 0.0:
        # Stand the lifted machine on an actual plinth rather than pinning it.
        # Spawning it in the air and setting `fixed=True` pins only the URDF base
        # link while the chassis stays a free body beneath, so the robot hangs and
        # topples: the gate reported a base tilt of 3.118 rad, which is upside
        # down, not a tilt. A support volume also keeps the stabilisers loaded
        # against something, which is what the stability contract assumes.
        # Put the support top where the ground plate would be for this chassis,
        # not level with the chassis itself. The stabilisers deploy 0.285 m below
        # a mount 0.05 m under the origin, reaching 0.18 m below the spawn height;
        # a support flush with the chassis is 0.18 m too tall, so the legs drive
        # into it and lever the machine over. That read as a base tilt of
        # 1.099 rad -- 63 degrees, a topple rather than a tilt.
        support_top_m = config.base_lift_m - _STABILIZER_REACH_BELOW_SPAWN_M
        scene.add_entity(
            genesis.morphs.Box(
                pos=(config.base_approach_m, 0.0, support_top_m / 2.0),
                size=(1.6, 1.6, max(support_top_m, 1.0e-3)),
                fixed=True,
                collision=True,
            ),
            surface=genesis.surfaces.Rough(color=(0.30, 0.32, 0.36)),
            name="elevated_base_support",
        )
    robot = scene.add_entity(
        genesis.morphs.URDF(
            file=str(robot_description_path()),
            pos=(config.base_approach_m, 0.0, 0.155 + config.base_lift_m),
            fixed=False,
            merge_fixed_links=False,
        ),
        name="p0_robot",
    )
    brush_entity = (
        add_runtime_brush(
            genesis,
            scene,
            config.brush_parameters,
            include_contact_fixture=config.include_r4_contact_fixture,
        )
        if config.brush_capability_mode is BrushCapabilityMode.SOFT_CONTACT
        else None
    )
    camera = _add_shared_camera(scene, config.camera_resolution, config.camera_spec)
    review_cameras = _add_review_cameras(scene) if config.render_review_frames else {}
    build_genesis_scene(scene)
    return GenesisBuiltRuntimeScene(
        scene=scene,
        ground=ground,
        robot=robot,
        brush_entity=brush_entity,
        camera=camera,
        review_cameras=review_cameras,
    )


def _add_shared_camera(
    scene: GenesisSceneProtocol,
    resolution: tuple[int, int] | None,
    spec: GenesisCameraSpec | None,
) -> GenesisCameraProtocol | None:
    if resolution is None and spec is None:
        return None
    selected = spec or GenesisCameraSpec(
        resolution=resolution or (960, 720),
        position_m=(3.2, -3.2, 2.4),
        lookat_m=(0.0, 0.0, 1.0),
    )
    return scene.add_camera(
        res=selected.resolution,
        pos=selected.position_m,
        lookat=selected.lookat_m,
        up=selected.up,
        fov=selected.field_of_view_deg,
        GUI=False,
    )


def _add_review_cameras(
    scene: GenesisSceneProtocol,
) -> dict[str, _CameraProtocol]:
    camera_specs = {
        "overview": ((3.0, -4.0, 2.4), (0.3, 0.0, 0.9), 38.0),
        "mast_base": ((2.0, -2.2, 1.2), (0.2, 0.0, 0.45), 36.0),
        "full_reach": ((8.0, -10.0, 6.5), (1.0, 0.0, 3.2), 50.0),
        "contact": ((-0.2, -1.25, 2.08), (-0.03, 0.0, 1.96), 34.0),
    }
    return {
        name: scene.add_camera(
            res=(960, 720),
            pos=position,
            lookat=lookat,
            up=(0.0, 0.0, 1.0),
            fov=fov,
            GUI=False,
        )
        for name, (position, lookat, fov) in camera_specs.items()
    }
