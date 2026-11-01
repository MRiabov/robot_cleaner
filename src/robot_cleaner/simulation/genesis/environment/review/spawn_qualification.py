# pyright: reportMissingTypeStubs=false, reportUnknownArgumentType=false
"""Rigid Genesis admission check of the O5 fixed-seed default spawn."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from math import asin, atan2, copysign, cos, pi, sin, sqrt
from pathlib import Path
from time import perf_counter
from typing import Annotated, Protocol, cast

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MOBILITY_HOLD_ELEVATION_RAD,
    MOBILITY_HOLD_EXTENSION_M,
    MOBILITY_HOLD_YAW_RAD,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.genesis.environment.residential_physics import (
    RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
    RESIDENTIAL_RESET_SETTLE_TIME_S,
    RESIDENTIAL_RIGID_PHYSICS_REVISION,
    RESIDENTIAL_SOLVER_SUBSTEPS,
    RESIDENTIAL_TIME_STEP_S,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    MOBILITY_HOLD_TARGETS,
    WHEEL_JOINT_NAMES,
    WheelDriveParameters,
)
from robot_cleaner.simulation.genesis.robot.manipulation.elastic_runtime import (
    GenesisRuntimeElasticMast,
)
from robot_cleaner.simulation.genesis.robot.reset import register_initial_robot_pose
from robot_cleaner.simulation.genesis.runtime.adapter import (
    _float_list,
    _float_matrix,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.scene.features.backyard.access_geometry import (
    point_in_polygon,
)
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    RobotSpawnCandidate,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObject

SPAWN_ADMISSION_REVISION = "m8-o5-rigid-spawn-v5"
_TERRAIN_SDF_RESOLUTION = 16
_TIMESTEP_S = RESIDENTIAL_TIME_STEP_S
_SETTLE_TIME_S = RESIDENTIAL_RESET_SETTLE_TIME_S
_FINAL_WINDOW_S = 0.25
_REPETITIONS = 3
_MAXIMUM_ATTITUDE_RAD = 12.0 * pi / 180.0
_MAXIMUM_PLANAR_SPEED_M_S = 0.02
_MAXIMUM_ANGULAR_SPEED_RAD_S = 0.05
_MAXIMUM_RESET_PLANAR_ERROR_M = 1.0e-4
_MAXIMUM_RESET_HEIGHT_ERROR_M = 1.0e-4
_MAXIMUM_RESET_ATTITUDE_ERROR_RAD = 1.0e-4
_WHEEL_RADIUS_M = 0.10
_WHEEL_SUPPORT_TOLERANCE_M = 0.01
_CHASSIS_WIDTH_M = 0.74
_CHASSIS_LENGTH_M = 0.92
_RESET_NEIGHBORHOOD_M = 1.0
_OBSTACLE_PROTRUSION_M = 0.12


class _TensorLike(Protocol):
    def detach(self) -> _TensorLike: ...

    def cpu(self) -> _TensorLike: ...

    def tolist(self) -> object: ...


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _Geom(Protocol):
    def set_friction(self, friction: float) -> None: ...


class _Link(Protocol):
    name: str
    idx_local: int
    geoms: tuple[_Geom, ...] | list[_Geom]

    def get_pos(self) -> _TensorLike: ...


class _Entity(Protocol):
    n_dofs: int
    joints: tuple[_Joint, ...] | list[_Joint]
    links: tuple[_Link, ...] | list[_Link]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_links_net_contact_force(self) -> object: ...

    def set_dofs_kp(self, kp: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_kv(self, kv: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_position(
        self,
        position: list[float],
        dofs_idx_local: list[int],
        *,
        zero_velocity: bool,
    ) -> None: ...

    def control_dofs_position(
        self, position: list[float], dofs_idx_local: list[int]
    ) -> None: ...

    def control_dofs_velocity(
        self, velocity: list[float], dofs_idx_local: list[int]
    ) -> None: ...


class _Camera(Protocol):
    def start_recording(self) -> None: ...

    def stop_recording(self, *, save_to_filename: str, fps: int) -> None: ...

    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(Protocol):
    def add_entity(
        self,
        morph: object,
        *,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> object: ...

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

    def get_state(self) -> object: ...

    def reset(self, run_state: object | None = None) -> None: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...


class SpawnResetResult(BaseModel):
    """Measured result from one reset and simulation-time settle."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repetition: Annotated[int, Field(ge=1)]
    settled_position_job_site_m: tuple[float, float, float]
    settled_quaternion_wxyz: tuple[float, float, float, float]
    minimum_final_wheels_supported: Annotated[int, Field(ge=0, le=4)]
    wheels_observed_in_final_contact: tuple[bool, bool, bool, bool]
    unintended_contact_link_ids: tuple[str, ...]
    maximum_abs_roll_rad: Annotated[float, Field(ge=0.0)]
    maximum_abs_pitch_rad: Annotated[float, Field(ge=0.0)]
    settled_planar_speed_m_s: Annotated[float, Field(ge=0.0)]
    settled_angular_speed_rad_s: Annotated[float, Field(ge=0.0)]
    footprint_inside_task_region: bool
    frame_path: str
    frame_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SpawnAdmissionManifest(BaseModel):
    """Digest-bound rigid measurement for one exact scene/default-spawn pair."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_revision: str = SPAWN_ADMISSION_REVISION
    seed: Annotated[int, Field(ge=0)]
    profile_id: str
    scene_specification_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    access_plan_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    terrain_heightfield_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    robot_description_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    robot_revision: str
    access_contract_revision: str
    spawn_candidate_id: str
    spawn_scene_seed: int
    spawn_sampling_seed: int
    spawn_sampler_revision: str
    initial_wheel_support_gaps_m: tuple[float, float, float, float]
    initial_position_job_site_m: tuple[float, float, float]
    initial_quaternion_xyzw: tuple[float, float, float, float]
    physics_backend: str = "Genesis rigid-body contact"
    physics_revision: str = RESIDENTIAL_RIGID_PHYSICS_REVISION
    terrain_entity_count: int = 1
    robot_entity_count: int = 1
    reset_neighborhood_collider_ids: tuple[str, ...]
    terrain_sdf_resolution: int = _TERRAIN_SDF_RESOLUTION
    timestep_s: float = _TIMESTEP_S
    solver_substeps: int = RESIDENTIAL_SOLVER_SUBSTEPS
    settle_time_s: float = _SETTLE_TIME_S
    repetitions: int = _REPETITIONS
    build_duration_s: Annotated[float, Field(ge=0.0)]
    evaluation_duration_s: Annotated[float, Field(ge=0.0)]
    maximum_reset_planar_error_m: Annotated[float, Field(ge=0.0)]
    maximum_reset_height_error_m: Annotated[float, Field(ge=0.0)]
    maximum_reset_attitude_error_rad: Annotated[float, Field(ge=0.0)]
    repeated_reset_pass: bool
    support_contact_pass: bool
    unintended_contact_pass: bool
    stability_pass: bool
    stationary_pass: bool
    task_region_pass: bool
    front_route_and_retreat_preflight_pass: bool
    rigid_spawn_admission_pass: bool
    claim_scope: tuple[str, ...]
    not_evaluated: tuple[str, ...]
    observations: tuple[SpawnResetResult, ...]
    settle_video_path: str
    settle_video_sha256: str


@dataclass(frozen=True)
class _RawSample:
    position_m: tuple[float, float, float]
    quaternion_wxyz: tuple[float, float, float, float]
    velocity_m_s_rad_s: tuple[float, float, float, float, float, float]
    wheel_contacts: tuple[bool, bool, bool, bool]
    wheel_supports: tuple[bool, bool, bool, bool]
    unintended_contact_link_ids: tuple[str, ...]


def render_o5_rigid_spawn_admission(
    seed: int,
    profile_id: str,
    output_dir: Path,
) -> Path:
    """Run repeated full-robot resets on the exact O1 collision terrain."""
    specification = build_o1_runtime_scene_specification(
        seed,
        profile_id,
        require_executable_front_route=True,
    )
    candidate = _default_spawn(specification)
    output_dir.mkdir(parents=True, exist_ok=True)
    evaluator = _RigidSpawnEvaluator(specification, candidate)
    observations: list[SpawnResetResult] = []
    evaluation_started = perf_counter()
    try:
        video_path = output_dir / "reset-settle.mp4"
        for repetition in range(1, _REPETITIONS + 1):
            samples = evaluator.run_reset(
                video_path=video_path if repetition == 1 else None
            )
            frame_path = output_dir / f"reset-{repetition}-settled.png"
            evaluator.capture_frame(frame_path)
            observations.append(
                _measurement(
                    repetition,
                    samples,
                    specification,
                    frame_path,
                )
            )
    finally:
        evaluator.close()
    evaluation_duration_s = perf_counter() - evaluation_started
    reset_errors = _reset_errors(tuple(observations))
    verdicts = evaluate_spawn_reset_observations(tuple(observations), reset_errors)
    front_route = next(
        route
        for route in specification.access_plan.routes
        if route.route_id == "route.front.nominal"
    )
    route_pass = (
        front_route.executable
        and front_route.safe_job_completion_pose_included
        and len(front_route.approach_window_ids) >= 2
    )
    manifest = SpawnAdmissionManifest(
        seed=seed,
        profile_id=profile_id,
        scene_specification_sha256=_data_model_digest(specification),
        access_plan_sha256=_data_model_digest(specification.access_plan),
        terrain_heightfield_sha256=_terrain_digest(specification),
        robot_description_sha256=sha256(
            robot_description_path().read_bytes()
        ).hexdigest(),
        robot_revision=specification.access_plan.robot_revision,
        access_contract_revision=specification.access_plan.contract_revision,
        spawn_candidate_id=candidate.candidate_id,
        spawn_scene_seed=candidate.scene_seed,
        spawn_sampling_seed=candidate.sampling_seed,
        spawn_sampler_revision=candidate.sampler_revision,
        initial_wheel_support_gaps_m=candidate.wheel_support_gaps_m,
        initial_position_job_site_m=(
            candidate.initial_pose.position_job_site_m.x_m,
            candidate.initial_pose.position_job_site_m.y_m,
            candidate.initial_pose.position_job_site_m.z_m,
        ),
        initial_quaternion_xyzw=candidate.initial_pose.quaternion_xyzw,
        reset_neighborhood_collider_ids=evaluator.collider_ids,
        build_duration_s=evaluator.build_duration_s,
        evaluation_duration_s=evaluation_duration_s,
        maximum_reset_planar_error_m=reset_errors[0],
        maximum_reset_height_error_m=reset_errors[1],
        maximum_reset_attitude_error_rad=reset_errors[2],
        repeated_reset_pass=verdicts[0],
        support_contact_pass=verdicts[1],
        unintended_contact_pass=verdicts[2],
        stability_pass=verdicts[3],
        stationary_pass=verdicts[4],
        task_region_pass=verdicts[5],
        front_route_and_retreat_preflight_pass=route_pass,
        rigid_spawn_admission_pass=all(verdicts) and route_pass,
        claim_scope=(
            "exact O1 collision heightfield",
            "complete articulated M3-R1 robot description",
            "repeated reset determinism",
            "wheel support contact",
            "robot-terrain unintended contact exclusion",
            "reset-neighborhood fixed scene-object contact exclusion",
            "settled attitude and velocity",
            "post-settle task-region containment",
        ),
        not_evaluated=(
            "collision with job site scene objects outside the reset neighborhood",
            "route execution or wheel propulsion",
            "mast deployment",
            "cleaning policy behavior",
        ),
        observations=tuple(observations),
        settle_video_path=video_path.name,
        settle_video_sha256=sha256(video_path.read_bytes()).hexdigest(),
    )
    manifest_path = output_dir / "o5-rigid-spawn-admission-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return manifest_path


def evaluate_spawn_reset_observations(
    observations: tuple[SpawnResetResult, ...],
    reset_errors: tuple[float, float, float],
) -> tuple[bool, bool, bool, bool, bool, bool]:
    """Apply the frozen numeric predicates independently from Genesis execution."""
    repeated_reset_pass = (
        len(observations) == _REPETITIONS
        and reset_errors[0] <= _MAXIMUM_RESET_PLANAR_ERROR_M
        and reset_errors[1] <= _MAXIMUM_RESET_HEIGHT_ERROR_M
        and reset_errors[2] <= _MAXIMUM_RESET_ATTITUDE_ERROR_RAD
    )
    support_contact_pass = all(
        item.minimum_final_wheels_supported == 4
        and sum(item.wheels_observed_in_final_contact) >= 3
        for item in observations
    )
    unintended_contact_pass = all(
        not item.unintended_contact_link_ids for item in observations
    )
    stability_pass = all(
        item.maximum_abs_roll_rad <= _MAXIMUM_ATTITUDE_RAD
        and item.maximum_abs_pitch_rad <= _MAXIMUM_ATTITUDE_RAD
        for item in observations
    )
    stationary_pass = all(
        item.settled_planar_speed_m_s <= _MAXIMUM_PLANAR_SPEED_M_S
        and item.settled_angular_speed_rad_s <= _MAXIMUM_ANGULAR_SPEED_RAD_S
        for item in observations
    )
    task_region_pass = all(item.footprint_inside_task_region for item in observations)
    return (
        repeated_reset_pass,
        support_contact_pass,
        unintended_contact_pass,
        stability_pass,
        stationary_pass,
        task_region_pass,
    )


class _RigidSpawnEvaluator:
    def __init__(
        self, specification: ResidentialSceneSpec, candidate: RobotSpawnCandidate
    ) -> None:
        self.specification = specification
        self.candidate = candidate
        gs = get_genesis_module(specification.seed)
        run_state = candidate.initial_pose
        xyzw = run_state.quaternion_xyzw
        scene = cast(
            _Scene,
            create_genesis_scene(
                gs,
                sim_options=gs.options.SimOptions(
                    dt=_TIMESTEP_S,
                    substeps=RESIDENTIAL_SOLVER_SUBSTEPS,
                    gravity=(0.0, 0.0, -9.81),
                ),
                rigid_options=gs.options.RigidOptions(
                    enable_collision=True,
                    enable_self_collision=False,
                    integrator=gs.integrator.implicitfast,
                ),
                vis_options=gs.options.VisOptions(
                    background_color=(0.82, 0.88, 0.94),
                    ambient_light=(0.60, 0.60, 0.60),
                    shadow=False,
                    plane_reflection=False,
                ),
                show_viewer=False,
            ),
        )
        self._scene = scene
        self._terrain = cast(
            _Entity,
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
                    collision=True,
                ),
                material=gs.materials.Rigid(
                    sdf_min_res=_TERRAIN_SDF_RESOLUTION,
                    sdf_max_res=_TERRAIN_SDF_RESOLUTION,
                ),
                surface=gs.surfaces.Rough(color=(0.30, 0.46, 0.22)),
                name=specification.terrain.semantic_id,
            ),
        )
        neighborhood = reset_neighborhood_objects(specification, candidate)
        for item in neighborhood:
            geometry = cast(BoxGeometry, item.geometry)
            scene.add_entity(
                gs.morphs.Box(
                    pos=(
                        geometry.center_x_m,
                        geometry.center_y_m,
                        geometry.center_z_m,
                    ),
                    size=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
                    euler=geometry.euler_deg,
                    fixed=True,
                    collision=True,
                ),
                surface=gs.surfaces.Rough(color=(0.74, 0.24, 0.16)),
                name=item.semantic_id,
            )
        self.collider_ids = tuple(item.semantic_id for item in neighborhood)
        self._robot = cast(
            _Entity,
            scene.add_entity(
                gs.morphs.URDF(
                    file=str(robot_description_path()),
                    pos=(
                        run_state.position_job_site_m.x_m,
                        run_state.position_job_site_m.y_m,
                        run_state.position_job_site_m.z_m,
                    ),
                    quat=(xyzw[3], xyzw[0], xyzw[1], xyzw[2]),
                    fixed=False,
                    merge_fixed_links=False,
                ),
                name="p0_robot",
            ),
        )
        camera_position, camera_target = _spawn_admission_camera_pose(
            specification, candidate
        )
        self._camera = scene.add_camera(
            res=(960, 720),
            pos=camera_position,
            lookat=camera_target,
            up=(0.0, 0.0, 1.0),
            fov=44.0,
            GUI=False,
            far=80.0,
        )
        started = perf_counter()
        build_genesis_scene(scene)
        self.build_duration_s = perf_counter() - started
        register_initial_robot_pose(scene, self._robot, run_state)
        self._joints = {joint.name: joint for joint in self._robot.joints}
        self._links = {link.name: link for link in self._robot.links}
        self._wheel_indices = [
            self._single_dof_index(name) for name in WHEEL_JOINT_NAMES
        ]
        self._wheel_link_indices = tuple(
            self._links[name].idx_local for name in WHEEL_JOINT_NAMES
        )
        self._hold_indices = [
            self._single_dof_index(name) for name, _ in MOBILITY_HOLD_TARGETS
        ]
        requested = run_state.actuator_positions
        expected = {
            "mast.yaw": MOBILITY_HOLD_YAW_RAD,
            "mast.elevation": MOBILITY_HOLD_ELEVATION_RAD,
            "mast.extension": MOBILITY_HOLD_EXTENSION_M,
            "stabilizer.left": 0.0,
            "stabilizer.right": 0.0,
            "camera.elevated.extension": 0.0,
        }
        if requested != expected:
            raise ValueError("O5_RIGID_SPAWN_MOBILITY_POSE_MISMATCH")
        self._hold_positions = [target for _, target in MOBILITY_HOLD_TARGETS]
        hold = WheelDriveParameters(
            timestep_s=_TIMESTEP_S,
            hold_velocity_gain=RESIDENTIAL_MOBILITY_HOLD_VELOCITY_GAIN,
        )
        self._robot.set_dofs_kp(
            [hold.hold_position_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        self._robot.set_dofs_kv(
            [hold.hold_velocity_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        for name in WHEEL_JOINT_NAMES:
            for geom in self._links[name].geoms:
                geom.set_friction(0.30)
        for link in self._terrain.links:
            for geom in link.geoms:
                geom.set_friction(0.30)
        self._elastic_mast = GenesisRuntimeElasticMast(self._robot)

    def run_reset(self, *, video_path: Path | None = None) -> tuple[_RawSample, ...]:
        self._scene.reset()
        self._robot.control_dofs_position(
            self._hold_positions, dofs_idx_local=self._hold_indices
        )
        self._robot.control_dofs_velocity(
            [0.0] * len(self._wheel_indices), dofs_idx_local=self._wheel_indices
        )
        samples: list[_RawSample] = []
        if video_path is not None:
            self._camera.start_recording()
        for step_index in range(round(_SETTLE_TIME_S / _TIMESTEP_S)):
            self._elastic_mast.prepare_step(0.0)
            self._scene.step()
            samples.append(self._sample())
            if video_path is not None and step_index % 3 == 0:
                self._camera.render(rgb=True, force_render=True)
        if video_path is not None:
            self._camera.stop_recording(
                save_to_filename=str(video_path),
                fps=round(1.0 / (_TIMESTEP_S * 3)),
            )
        return tuple(samples)

    def capture_frame(self, path: Path) -> None:
        rgb, _, _, _ = self._camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("O5_RIGID_SPAWN_CAMERA_NO_RGB")
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(path)

    def close(self) -> None:
        self._scene.destroy()

    def _sample(self) -> _RawSample:
        qpos = _float_list(self._robot.get_qpos())
        velocities = _float_list(self._robot.get_dofs_velocity())
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        contacts = tuple(_has_contact(force) for force in contact_forces)
        wheel_contacts = cast(
            tuple[bool, bool, bool, bool],
            tuple(contacts[index] for index in self._wheel_link_indices),
        )
        wheel_supports = cast(
            tuple[bool, bool, bool, bool],
            tuple(
                self._wheel_is_supported(self._links[name])
                for name in WHEEL_JOINT_NAMES
            ),
        )
        unintended = tuple(
            link.name
            for link in self._robot.links
            if link.idx_local not in self._wheel_link_indices
            and contacts[link.idx_local]
        )
        return _RawSample(
            position_m=(qpos[0], qpos[1], qpos[2]),
            quaternion_wxyz=(qpos[3], qpos[4], qpos[5], qpos[6]),
            velocity_m_s_rad_s=cast(
                tuple[float, float, float, float, float, float],
                tuple(velocities[:6]),
            ),
            wheel_contacts=wheel_contacts,
            wheel_supports=wheel_supports,
            unintended_contact_link_ids=unintended,
        )

    def _wheel_is_supported(self, link: _Link) -> bool:
        position = _float_list(link.get_pos())
        ground_height_m = self.specification.terrain.height_at_m(
            position[0], position[1]
        )
        return (
            position[2] - _WHEEL_RADIUS_M
            <= ground_height_m + _WHEEL_SUPPORT_TOLERANCE_M
        )

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]


def _default_spawn(specification: ResidentialSceneSpec) -> RobotSpawnCandidate:
    return next(
        item
        for item in specification.access_plan.spawn_candidates
        if item.candidate_id == specification.access_plan.default_spawn_candidate_id
    )


def _spawn_admission_camera_pose(
    specification: ResidentialSceneSpec,
    candidate: RobotSpawnCandidate,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Frame wheel support from the property side of the frontage edge."""
    by_id = {item.semantic_id: item for item in specification.objects}
    road = cast(BoxGeometry, by_id["job_site.road"].geometry)
    door = cast(BoxGeometry, by_id["house.door.front"].geometry)
    delta_x_m = door.center_x_m - road.center_x_m
    delta_y_m = door.center_y_m - road.center_y_m
    distance_m = sqrt(delta_x_m**2 + delta_y_m**2)
    if distance_m <= 1.0e-9:
        raise ValueError("O5_RIGID_SPAWN_CAMERA_FRAME_DEGENERATE")
    houseward = (delta_x_m / distance_m, delta_y_m / distance_m)
    lateral = (-houseward[1], houseward[0])
    spawn = candidate.initial_pose.position_job_site_m
    return (
        (
            spawn.x_m + 1.4 * houseward[0] + 2.4 * lateral[0],
            spawn.y_m + 1.4 * houseward[1] + 2.4 * lateral[1],
            spawn.z_m + 1.15,
        ),
        (spawn.x_m, spawn.y_m, spawn.z_m + 0.12),
    )


def reset_neighborhood_objects(
    specification: ResidentialSceneSpec, candidate: RobotSpawnCandidate
) -> tuple[SceneObject, ...]:
    """Select only protruding fixed boxes close enough to contact after reset."""
    run_state = candidate.initial_pose.position_job_site_m
    minimum_x_m = run_state.x_m - _CHASSIS_LENGTH_M / 2.0 - _RESET_NEIGHBORHOOD_M
    maximum_x_m = run_state.x_m + _CHASSIS_LENGTH_M / 2.0 + _RESET_NEIGHBORHOOD_M
    minimum_y_m = run_state.y_m - _CHASSIS_WIDTH_M / 2.0 - _RESET_NEIGHBORHOOD_M
    maximum_y_m = run_state.y_m + _CHASSIS_WIDTH_M / 2.0 + _RESET_NEIGHBORHOOD_M
    support_height_m = specification.terrain.height_at_m(run_state.x_m, run_state.y_m)
    return tuple(
        item
        for item in specification.objects
        if isinstance(item.geometry, BoxGeometry)
        and not _is_ground_support(item)
        and item.geometry.world_frame_bounds.maximum.x_m > minimum_x_m
        and item.geometry.world_frame_bounds.minimum.x_m < maximum_x_m
        and item.geometry.world_frame_bounds.maximum.y_m > minimum_y_m
        and item.geometry.world_frame_bounds.minimum.y_m < maximum_y_m
        and (
            item.geometry.world_frame_bounds.maximum.z_m
            > support_height_m + _OBSTACLE_PROTRUSION_M
        )
    )


def _is_ground_support(item: SceneObject) -> bool:
    return "traversable" in item.tags or "front-lawn" in item.tags


def _measurement(
    repetition: int,
    samples: tuple[_RawSample, ...],
    specification: ResidentialSceneSpec,
    frame_path: Path,
) -> SpawnResetResult:
    final_count = round(_FINAL_WINDOW_S / _TIMESTEP_S)
    final_window = samples[-final_count:]
    final = samples[-1]
    attitudes = tuple(_roll_pitch_yaw(item.quaternion_wxyz) for item in samples)
    final_attitude = attitudes[-1]
    footprint = _oriented_footprint(
        final.position_m[0], final.position_m[1], final_attitude[2]
    )
    inside = all(
        point_in_polygon(point, specification.stay_region)
        and not any(
            point_in_polygon(point, region) for region in specification.no_go_regions
        )
        for point in footprint
    )
    return SpawnResetResult(
        repetition=repetition,
        settled_position_job_site_m=final.position_m,
        settled_quaternion_wxyz=final.quaternion_wxyz,
        minimum_final_wheels_supported=min(
            sum(item.wheel_supports) for item in final_window
        ),
        wheels_observed_in_final_contact=cast(
            tuple[bool, bool, bool, bool],
            tuple(
                any(item.wheel_contacts[index] for item in final_window)
                for index in range(4)
            ),
        ),
        unintended_contact_link_ids=tuple(
            sorted(
                {
                    link_id
                    for item in samples
                    for link_id in item.unintended_contact_link_ids
                }
            )
        ),
        maximum_abs_roll_rad=max(abs(item[0]) for item in attitudes),
        maximum_abs_pitch_rad=max(abs(item[1]) for item in attitudes),
        settled_planar_speed_m_s=sqrt(
            final.velocity_m_s_rad_s[0] ** 2 + final.velocity_m_s_rad_s[1] ** 2
        ),
        settled_angular_speed_rad_s=sqrt(
            sum(value**2 for value in final.velocity_m_s_rad_s[3:])
        ),
        footprint_inside_task_region=inside,
        frame_path=frame_path.name,
        frame_sha256=sha256(frame_path.read_bytes()).hexdigest(),
    )


def _reset_errors(
    observations: tuple[SpawnResetResult, ...],
) -> tuple[float, float, float]:
    first = observations[0]
    first_rpy = _roll_pitch_yaw(first.settled_quaternion_wxyz)
    planar_errors: list[float] = []
    height_errors: list[float] = []
    attitude_errors: list[float] = []
    for item in observations[1:]:
        dx = item.settled_position_job_site_m[0] - first.settled_position_job_site_m[0]
        dy = item.settled_position_job_site_m[1] - first.settled_position_job_site_m[1]
        planar_errors.append(sqrt(dx**2 + dy**2))
        height_errors.append(
            abs(
                item.settled_position_job_site_m[2]
                - first.settled_position_job_site_m[2]
            )
        )
        rpy = _roll_pitch_yaw(item.settled_quaternion_wxyz)
        attitude_errors.append(
            max(
                abs(_wrap_angle(value - expected))
                for value, expected in zip(rpy, first_rpy)
            )
        )
    return (
        max(planar_errors, default=0.0),
        max(height_errors, default=0.0),
        max(attitude_errors, default=0.0),
    )


def _oriented_footprint(x_m: float, y_m: float, yaw_rad: float) -> tuple[Point2D, ...]:
    half_width = _CHASSIS_WIDTH_M / 2.0
    half_length = _CHASSIS_LENGTH_M / 2.0
    return tuple(
        Point2D(
            x_m=x_m + local_x * cos(yaw_rad) - local_y * sin(yaw_rad),
            y_m=y_m + local_x * sin(yaw_rad) + local_y * cos(yaw_rad),
        )
        for local_x, local_y in (
            (-half_length, -half_width),
            (-half_length, half_width),
            (half_length, half_width),
            (half_length, -half_width),
        )
    )


def _roll_pitch_yaw(
    quaternion_wxyz: tuple[float, float, float, float],
) -> tuple[float, float, float]:
    w, x, y, z = quaternion_wxyz
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_sine = 2.0 * (w * y - z * x)
    pitch = (
        copysign(pi / 2.0, pitch_sine) if abs(pitch_sine) >= 1.0 else asin(pitch_sine)
    )
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return roll, pitch, yaw


def _wrap_angle(value: float) -> float:
    return (value + pi) % (2.0 * pi) - pi


def _has_contact(force: list[float]) -> bool:
    return sum(component * component for component in force) > 1.0e-8


def _data_model_digest(data_model: object) -> str:
    document = cast(object, data_model).model_dump(mode="json")  # type: ignore[attr-defined]
    return sha256(
        dumps(document, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _terrain_digest(specification: ResidentialSceneSpec) -> str:
    terrain = specification.terrain
    document = {
        "origin": (terrain.origin_x_m, terrain.origin_y_m),
        "horizontal_scale_m": terrain.horizontal_scale_m,
        "vertical_scale_m": terrain.vertical_scale_m,
        "height_samples": terrain.height_samples,
    }
    return sha256(
        dumps(document, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
