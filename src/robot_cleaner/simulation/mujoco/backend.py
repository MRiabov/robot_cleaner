"""The MuJoCo backend adapter behind the simulator-neutral contracts.

It owns reset, stepping, simulation time, measurement, and rendering. Commands
only apply targets; time advances only when the caller asks for steps.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import copysign, isfinite
from time import perf_counter
from typing import Any

import numpy as np
import structlog

from robot_cleaner.policy.features.cleaning.brush_pose.models import (
    BrushPoseContract,
    BrushPoseEstimate,
    BrushPoseTiming,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAXIMUM_ANGULAR_RADPS,
    MAXIMUM_LINEAR_MPS,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushCapabilityMode,
    BrushParameters,
)
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastParameters,
)
from robot_cleaner.simulation.infrastructure.bindings.brush_pose_binding import (
    BrushPoseReader,
    build_brush_pose_reader,
    carrier_pose_from_head,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    BrushCarrierPose,
    ChassisTilt,
    ReviewBox,
    SensorId,
    SimulationFault,
    SimulationFaultCode,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.mujoco.binding import MuJoCoBinding
from robot_cleaner.simulation.mujoco.kinematics import (
    assign_extension,
    extension_section_targets,
    limit_mast_hinges,
    measure_mast_kinematics,
    measured_chassis_rotation,
    resolve_mast_stations,
    sequenced_extension_section_targets,
)
from robot_cleaner.simulation.mujoco.models import (
    BASE_CLEARANCE_M,
    CONTROL_TICK_S,
    DRIVEN_WHEEL_JOINTS,
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_TOTAL_MAX_M,
    MUJOCO_BACKEND_REVISION,
    PHYSICS_SUBSTEP_S,
    SETTLE_TICKS,
    SUBSTEPS_PER_TICK,
    WHEEL_ACCELERATION_MPS2,
    WHEEL_HALF_TRACK_M,
    WHEEL_RADIUS_M,
    BrushRepresentation,
    MastPose,
    MastRepresentation,
    MuJoCoCamera,
    MuJoCoSceneStats,
    MuJoCoSimulationClock,
    MuJoCoSpawn,
    RobotBuildOptions,
    TiltFilter,
    measured_mast,
    spawn_quaternion,
)
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import (
    OUTRIGGER_LOCK_INTERLOCK_M,
    OutriggerLock,
    add_outrigger_anchor,
    add_outrigger_locks,
    build_robot_spec,
    capture_outrigger_anchor,
)
from robot_cleaner.simulation.mujoco.scene import (
    STATIC_CONAFFINITY,
    STATIC_CONTYPE,
    add_review_boxes,
    add_scene,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

logger = structlog.get_logger(__name__)

# Measured on the built URDF: a positive wheel angular target about the +Y axle
# drives the chassis along +X. The sign is a measured fact, verified by
# `test_wheel_direction_matches_the_actuator_command`.
WHEEL_DIRECTION = 1.0


class MuJoCoBackend:
    """A built MuJoCo scene implementing the backend and runtime ports."""

    def __init__(
        self,
        *,
        spec: Any,
        spawn: MuJoCoSpawn,
        seed: int,
        brush_parameters: BrushParameters,
        brush_representation: BrushRepresentation,
        mast_representation: MastRepresentation,
        scene_stats: MuJoCoSceneStats,
        elastic_mast: ElasticMastParameters,
    ) -> None:
        mujoco = native_mujoco()
        compile_started = perf_counter()
        self._mechanism = spec.compile()
        compile_seconds = perf_counter() - compile_started
        self._data = mujoco.MjData(self._mechanism)
        self.time_step_s = CONTROL_TICK_S
        self.clock = MuJoCoSimulationClock(CONTROL_TICK_S)
        self.binding = MuJoCoBinding.resolve(self._mechanism)
        self.seed = seed
        self.spawn = spawn
        self.brush_parameters = brush_parameters
        self.brush_representation = brush_representation
        self.mast_representation = mast_representation
        self.elastic_mast = elastic_mast
        self.scene_stats = scene_stats.model_copy(
            update={
                "body_count": int(self._mechanism.nbody),
                "geom_count": int(self._mechanism.ngeom),
                "degree_of_freedom_count": int(self._mechanism.nv),
                "compile_seconds": compile_seconds,
            }
        )
        self._faults: list[SimulationFault] = []
        self._sequence_id = 0
        self._water_enabled = False
        # The pose a mast actuator command drives. A mast actuator command
        # installs a target
        # and each step walks the applied pose toward it at the axis rates, so
        # no mast actuator command asks a joint for a displacement it cannot
        # deliver in one tick. Both are bounded against the measured joints
        # (runtime ADR 04).
        self._mast_pose = MastPose.at(
            (
                spawn.mast_yaw_rad,
                spawn.mast_elevation_rad,
                spawn.mast_extension_m,
            )
        )
        # The travel each extension joint was last commanded to. A section below
        # one that has not arrived holds this instead of the commanded split, so
        # a blocked tip spends no lower stroke.
        self._mast_section_targets: tuple[float, ...] = (0.0,) * len(
            MAST_EXTENSION_JOINTS
        )
        self._stabilizer_target = spawn.stabilizer_m
        # Left and right ground speed targets, in metres per second. The setpoint
        # is what the runtime asked for; the target is what the ramp has reached.
        self._wheel_setpoint: tuple[float, float] = (0.0, 0.0)
        self._wheel_target: tuple[float, float] = (0.0, 0.0)
        self._snapshot_cache: SimulationRuntimeStateSnapshot | None = None
        self._mast_stations = resolve_mast_stations(self._mechanism)
        self._anchor_eq_id = int(self._mechanism.equality("outrigger_anchor").id)
        self.outrigger_lock = OutriggerLock(self._mechanism, self._data)
        self.tilt_filter = TiltFilter()
        self._renderer: Any | None = None
        self._render_options: Any | None = None
        self._last_head_position = np.asarray(
            self._data.xpos[self.binding.cleaning_head_body_id], dtype=float
        )
        self._last_head_time_s = 0.0
        self._head_speed_m_s: float | None = None
        self._brush_pose_timing = BrushPoseTiming()
        self._brush_pose_contract = BrushPoseContract()
        self._brush_pose_reader: BrushPoseReader | None = None
        self._reset_data_to_spawn()
        yaw_address = self.binding.joints.get(ActuatorId.MAST_YAW)
        elevation_address = self.binding.joints.get(ActuatorId.MAST_ELEVATION)
        self._brush_pose_reader = build_brush_pose_reader(
            data=self._data,
            chassis_rotation_scene=self._measured_chassis_rotation(),
            timing=self._brush_pose_timing,
            contract=self._brush_pose_contract,
            section_marker_geom_ids=self.binding.mast_station_marker_geom_ids,
            section_mount_offsets_m=self.binding.mast_station_mount_offsets_m,
            head_marker_geom_ids=self.binding.head_marker_geom_ids,
            carrier_positions_m=self.binding.head_marker_positions_m,
            slide_qpos_addresses=self.binding.mast_station_slide_qpos_addresses,
            first_station_axial_m=self.binding.mast_station_first_axial_m,
            head_body_id=self.binding.cleaning_head_body_id,
            camera_body_id=self.binding.elevated_camera_body_id,
            chassis_body_id=self.binding.chassis_body_id,
            pivot_body_id=self.binding.mast_pivot_body_id,
            yaw_qpos_address=(
                -1 if yaw_address is None else yaw_address.qpos_addresses[0]
            ),
            elevation_qpos_address=(
                -1 if elevation_address is None else elevation_address.qpos_addresses[0]
            ),
        )

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        return tuple(self._faults)

    @property
    def mechanism(self) -> Any:
        return self._mechanism

    @property
    def data(self) -> Any:
        return self._data

    @property
    def backend_revision(self) -> str:
        return MUJOCO_BACKEND_REVISION

    @property
    def stabilizer_target_m(self) -> float:
        """Return the extension the deployment actuators are chasing."""
        return self._stabilizer_target

    @property
    def physics_substep_s(self) -> float:
        return PHYSICS_SUBSTEP_S

    @property
    def substeps_per_tick(self) -> int:
        return SUBSTEPS_PER_TICK

    # -- lifecycle ---------------------------------------------------------

    def reset(self, seed: int | None = None) -> SimulationRuntimeStateSnapshot:
        """Return to the validated spawn, settle, and clear every job record."""
        if seed is not None and seed < 0:
            raise ValueError("MuJoCo seed must be non-negative")
        if seed is not None:
            self.seed = seed
        self._faults.clear()
        self._sequence_id = 0
        self._water_enabled = False
        self._snapshot_cache = None
        self._mast_pose = MastPose.at(
            (
                self.spawn.mast_yaw_rad,
                self.spawn.mast_elevation_rad,
                self.spawn.mast_extension_m,
            )
        )
        self._stabilizer_target = self.spawn.stabilizer_m
        self._reset_data_to_spawn()
        self._mast_pose.reset(self._measured_mast())
        logger.info("simulation.scene_reset", backend="mujoco", seed=self.seed)
        return self.observe()

    def close(self) -> None:
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None
        logger.info(
            "simulation.scene_closed",
            backend="mujoco",
            seed=self.seed,
            simulation_time_s=self.clock.now_s,
        )

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot:
        """Advance exactly `steps` control ticks, each five physics substeps."""
        if steps <= 0:
            raise ValueError("steps must be positive")
        mujoco = native_mujoco()
        started_head = np.asarray(
            self._data.xpos[self.binding.cleaning_head_body_id], dtype=float
        )
        for _ in range(steps):
            self._ramp_wheel_targets()
            self._advance_mast_pose()
            self.outrigger_lock.update(self._stabilizer_target)
            limit_mast_hinges(self._mechanism, self._data, self._mast_stations)
            for _ in range(SUBSTEPS_PER_TICK):
                mujoco.mj_step(self._mechanism, self._data)
            self._mast_pose.update_blocked(self._measured_mast(), self.clock.now_s)
            self.clock.advanced()
            self._sequence_id += 1
            # The sensor data belongs to the step that just ended, so its
            # timestamp is the new simulation time.
            self.tilt_filter.update(
                self._sensor_vector(SensorId.CHASSIS_IMU_ACCELEROMETER),
                self._sensor_vector(SensorId.CHASSIS_IMU_GYROSCOPE),
                observed_at_s=self.clock.now_s,
                dt_s=CONTROL_TICK_S,
            )
        self._snapshot_cache = None
        elapsed_s = steps * CONTROL_TICK_S
        displacement = (
            np.asarray(self._data.xpos[self.binding.cleaning_head_body_id], dtype=float)
            - started_head
        )
        self._head_speed_m_s = (
            float(np.linalg.norm(displacement)) / elapsed_s if elapsed_s > 0.0 else None
        )
        return self.observe()

    def halt_motion(self) -> None:
        """Zero wheel targets and hold the measured mast pose without stepping.

        A halt holds the support; it does not give it up. Releasing the
        outrigger weld here would let the base drift under a loaded mast at the
        exact moment the runtime asked for stillness. The weld is released by a
        drive actuator command instead, so it never becomes a way to move the
        base.
        """
        self._wheel_setpoint = (0.0, 0.0)
        self._wheel_target = (0.0, 0.0)
        self._set_wheel_targets(0.0, 0.0)
        self._mast_pose.reset(self._measured_mast())
        self._apply_mast_target()
        self._water_enabled = False
        self._sequence_id += 1
        self._snapshot_cache = None

    # -- commands ----------------------------------------------------------

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        """Apply a bounded wheel target; advance no time."""
        self.set_outrigger_anchor(False)
        if (
            abs(actuator_command.linear_velocity_mps) > MAXIMUM_LINEAR_MPS + 1.0e-9
            or abs(actuator_command.angular_velocity_radps)
            > MAXIMUM_ANGULAR_RADPS + 1.0e-9
        ):
            return self._reject_drive(
                actuator_command,
                f"drive target exceeds mechanism envelope: "
                f"{actuator_command.linear_velocity_mps:.2f} m/s, "
                f"{actuator_command.angular_velocity_radps:.2f} rad/s",
            )
        self._request_wheel_velocities(
            actuator_command.linear_velocity_mps,
            actuator_command.angular_velocity_radps,
        )
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=actuator_command.linear_velocity_mps,
            applied_angular_velocity_radps=actuator_command.angular_velocity_radps,
        )

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        """Apply a bounded mast pose; advance no time."""
        failure = self._mast_limit_failure(
            actuator_command.yaw_rad,
            actuator_command.elevation_rad,
            actuator_command.extension_m,
        )
        if failure is not None:
            self._faults.append(failure)
            return ActuatorCommandResult(
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="mast_position",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        self._mast_pose.install_position(
            (
                actuator_command.yaw_rad,
                actuator_command.elevation_rad,
                actuator_command.extension_m,
            )
        )
        self._apply_mast_target()
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="mast_position",
        )

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        """Install a persistent bounded mast velocity command; advance no time."""
        if (
            abs(actuator_command.yaw_velocity_radps) > MAXIMUM_MAST_YAW_RADPS + 1.0e-9
            or abs(actuator_command.elevation_velocity_radps)
            > MAXIMUM_MAST_ELEVATION_RADPS + 1.0e-9
            or abs(actuator_command.extension_velocity_mps)
            > MAXIMUM_MAST_EXTENSION_MPS + 1.0e-9
        ):
            failure = SimulationFault(
                code=SimulationFaultCode.ACTUATOR_LIMIT,
                simulation_time_s=self.clock.now_s,
                detail="mast velocity exceeds mechanism envelope",
            )
            self._faults.append(failure)
            return ActuatorCommandResult(
                actuator_command_sequence_id=actuator_command.sequence_id,
                completed_at_s=self.clock.now_s,
                actuator_command_type="mast_velocity",
                status=ActuatorCommandResultStatus.REJECTED,
                failure_reason=failure.code,
            )
        # A mast velocity command steers the pose already commanded, not the
        # measured one. Adopting the measured pose on every tick would let a
        # zero-velocity hold track its own sag: the position servo would chase a
        # target that follows gravity. `MastPose.advance` re-bases a released or
        # reversed axis onto the measurement only when that axis had reached its
        # lead, so the lead never outlives the push and the actuator command
        # still cannot run away from the arm.
        self._mast_pose.install_velocity(
            (
                actuator_command.yaw_velocity_radps,
                actuator_command.elevation_velocity_radps,
                actuator_command.extension_velocity_mps,
            )
        )
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="mast_velocity",
        )

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        self._water_enabled = actuator_command.enabled
        self._sequence_id += 1
        self._snapshot_cache = None
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            actuator_command_type="water_set",
        )

    # -- measurement -------------------------------------------------------

    def observe(self) -> SimulationRuntimeStateSnapshot:
        if self._snapshot_cache is not None:
            return self._snapshot_cache.model_copy(deep=True)
        base = self.binding.base_qpos_address
        base_dof = self.binding.base_dof_address
        qpos = self._data.qpos
        qvel = self._data.qvel
        joint_positions = {
            semantic_id: sum(float(qpos[address]) for address in binding.qpos_addresses)
            for semantic_id, binding in self.binding.joints.items()
        }
        contacts = self._contact_channels()
        compression, maximum_compression = self._brush_compressions()
        deflection = self._mast_deflection()
        snapshot = SimulationRuntimeStateSnapshot(
            sequence_id=self._sequence_id,
            simulation_time_s=self.clock.now_s,
            chassis_position_m=(
                float(qpos[base]),
                float(qpos[base + 1]),
                float(qpos[base + 2]),
            ),
            chassis_quaternion_wxyz=(
                float(qpos[base + 3]),
                float(qpos[base + 4]),
                float(qpos[base + 5]),
                float(qpos[base + 6]),
            ),
            chassis_velocity=(
                float(qvel[base_dof]),
                float(qvel[base_dof + 1]),
                float(qvel[base_dof + 2]),
                float(qvel[base_dof + 3]),
                float(qvel[base_dof + 4]),
                float(qvel[base_dof + 5]),
            ),
            chassis_tilt=ChassisTilt(
                roll_rad=self.tilt_filter.roll_rad,
                pitch_rad=self.tilt_filter.pitch_rad,
                observed_at_s=self.tilt_filter.observed_at_s,
            ),
            joint_positions=joint_positions,
            joint_limits=self.binding.joint_limits,
            joint_efforts={
                semantic_id: float(self._data.qfrc_actuator[binding.dof_addresses[-1]])
                for semantic_id, binding in self.binding.joints.items()
            },
            contacts=contacts,
            water_enabled=self._water_enabled,
            brush_capability_mode=(
                BrushCapabilityMode.SOFT_CONTACT
                if self.brush_representation is BrushRepresentation.TUFT_ARRAY
                else BrushCapabilityMode.VISUAL_ONLY
            ),
            brush_revision=self.brush_parameters.revision,
            brush_compression_m=compression,
            maximum_brush_compression_m=maximum_compression,
            elastic_mast_revision=self.elastic_mast.revision,
            elastic_mast_deflection_m=deflection[0],
            elastic_mast_deflection_magnitude_m=deflection[1],
            elastic_mast_maximum_curvature_rad_m=deflection[2],
            elastic_mast_head_speed_m_s=self._head_speed_m_s,
            elastic_mast_measurement_valid=(
                deflection[1] is not None
                and deflection[1] <= self.elastic_mast.maximum_head_deflection_m
            ),
            mast_applied_pose=self._mast_pose.applied,
            blocked_mast_axes=self._mast_pose.blocked,
        )
        self._snapshot_cache = snapshot
        return snapshot.model_copy(deep=True)

    def observe_joint_positions(self) -> dict[ActuatorId, float]:
        return self.observe().joint_positions

    def observe_base_pose(
        self,
    ) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
        snapshot = self.observe()
        return snapshot.chassis_position_m, snapshot.chassis_quaternion_wxyz

    def observe_brush_compression(self) -> float | None:
        return self.observe().brush_compression_m

    def _tuft_samples(self) -> list[tuple[np.ndarray, float]]:
        """Return each tuft's tip position and its compression.

        Position and compression are read from the same body, by name, so the
        pairing cannot depend on the order two independent lists were built in.
        """
        samples: list[tuple[np.ndarray, float]] = []
        for index in range(int(self._mechanism.ngeom)):
            name = (
                self._mechanism.body(int(self._mechanism.geom_bodyid[index])).name or ""
            )
            if not name.startswith("tuft_"):
                continue
            # A tuft also carries visible bristles; the contact sphere is the
            # only geom whose outside face is the declared tip.
            if int(self._mechanism.geom_contype[index]) == 0:
                continue
            joint = self._mechanism.joint(name)
            compression = max(0.0, -float(self._data.qpos[int(joint.qposadr[0])]))
            samples.append(
                (np.asarray(self._data.geom_xpos[index], dtype=float), compression)
            )
        return samples

    def brush_center_world_frame(self) -> tuple[float, float, float]:
        """Return the mean tip position: the bed's geometric envelope centre."""
        positions = [position for position, _ in self._tuft_samples()]
        if not positions:
            head = np.asarray(
                self._data.xpos[self.binding.cleaning_head_body_id], dtype=float
            )
            return (float(head[0]), float(head[1]), float(head[2]))
        mean = np.mean(positions, axis=0)
        return (float(mean[0]), float(mean[1]), float(mean[2]))

    def brush_carrier_pose(self) -> BrushCarrierPose:
        """Return the rigid carrier's sector from the simulator's head pose.

        The carrier is concentric with the tip envelope, whose axis lies along
        the head's lateral axis `tip_radius_m` behind the tip at the head face,
        and whose arc is centred on the head's forward axis.
        """
        head = self.binding.cleaning_head_body_id
        rotation = np.asarray(self._data.xmat[head], dtype=float).reshape(3, 3)
        return carrier_pose_from_head(
            origin=np.asarray(self._data.xpos[head], dtype=float),
            face=rotation[:, 0],
            lateral=rotation[:, 1],
            parameters=self.brush_parameters,
        )

    def brush_pose_estimate(self) -> BrushPoseEstimate | None:
        """Return the optical channel's estimate for this step, if it is built."""
        reader = self._brush_pose_reader
        if reader is None:
            return None
        return reader.read(
            data=self._data,
            chassis_rotation_scene=self._measured_chassis_rotation(),
            sequence_id=self._sequence_id,
            now_s=self.clock.now_s,
        )

    def brush_carrier_pose_from_channel(self) -> BrushCarrierPose | None:
        """Return the carrier sector the optical channel measured, or `None`.

        The estimate is in the robot frame; the cleaning executor works in the
        scene frame, so the same measured chassis rotation the camera used maps
        it back. `None` means the channel is not usable and the consumer must
        choose its fallback.
        """
        estimate = self.brush_pose_estimate()
        reader = self._brush_pose_reader
        if estimate is None or reader is None:
            return None
        return reader.carrier_pose(
            estimate=estimate,
            snapshot=self.observe(),
            chassis_rotation_scene=self._measured_chassis_rotation(),
            parameters=self.brush_parameters,
        )

    def _measured_chassis_rotation(self) -> np.ndarray:
        return measured_chassis_rotation(self.observe())

    def engaged_tip_count(self) -> int:
        """Return how many tips carry compression."""
        threshold = self.brush_parameters.minimum_compression_m
        return sum(
            1 for _, compression in self._tuft_samples() if compression >= threshold
        )

    def wall_return_contacts(self, ids: Sequence[str]) -> tuple[str, ...]:
        return MuJoCoBinding.wall_return_contacts(self._mechanism, self._data, ids)

    def contact_center_world_frame(self) -> tuple[float, float, float]:
        """Return the centroid of the tips carrying compression.

        The bed is convex, so its mean tip sits behind the tangent point and a
        measure over the whole bed aims behind the glass. When nothing is
        engaged there is no contact point, and the envelope centre stands in so
        a caller still has a finite position to converge on.
        """
        threshold = self.brush_parameters.minimum_compression_m
        engaged = [
            position
            for position, compression in self._tuft_samples()
            if compression >= threshold
        ]
        if not engaged:
            return self.brush_center_world_frame()
        mean = np.mean(engaged, axis=0)
        return (float(mean[0]), float(mean[1]), float(mean[2]))

    def support_loads_n(self) -> tuple[float, float]:
        """Return the measured normal load on each outrigger pad.

        A retracted or hovering outrigger reads zero, not a declared constant.
        """
        mujoco = native_mujoco()
        left = self.binding.contact_geom_ids[SensorId.STABILIZER_LEFT_CONTACT]
        right = self.binding.contact_geom_ids[SensorId.STABILIZER_RIGHT_CONTACT]
        loads = [0.0, 0.0]
        force = np.zeros(6, dtype=float)
        for index in range(int(self._data.ncon)):
            contact = self._data.contact[index]
            geoms = {int(contact.geom1), int(contact.geom2)}
            if not geoms & (left | right):
                continue
            mujoco.mj_contactForce(self._mechanism, self._data, index, force)
            if geoms & left:
                loads[0] += max(0.0, float(force[0]))
            if geoms & right:
                loads[1] += max(0.0, float(force[0]))
        return (loads[0], loads[1])

    def set_mast_pose(self, *, extension_m: float, elevation_rad: float) -> None:
        """Setup action: walk the mast to a named pose; never advances time.

        The caller owns the reason and the acceptance. The cleaning pass opens at
        the pose its first stroke starts from; the manual return uses the travel
        pose after a refused entry, where the gate authorizes no mast actuator
        command. The target is walked at the declared axis rates on the following
        steps, exactly as a commanded pose is, and nothing here reads or
        manufactures the support interlock.
        """
        self._mast_pose.install_position((0.0, elevation_rad, extension_m))
        self._apply_mast_target()
        self._snapshot_cache = None

    def brush_travel_rates(
        self, delta_m: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        """Return mast axis rates that carry the brush by `delta_m` in one tick.

        The delta is in the chassis frame: `+x` forward, `+y` left, `+z` up. A
        technician moves the brush through space, not the joints, so the held
        keys name a direction and the measured forward kinematics turns it into
        yaw, elevation, and telescope rates. A direction the arm cannot produce
        is answered with the closest one it can, bounded by the declared axis
        rates, so the actuator command is always one the runtime will forward.
        """
        kinematics = measure_mast_kinematics(self)
        joints = self.observe_joint_positions()
        pose = (
            joints.get(ActuatorId.MAST_YAW, 0.0),
            joints.get(ActuatorId.MAST_ELEVATION, 0.0),
            joints.get(ActuatorId.MAST_EXTENSION, 0.0),
        )
        rotation = np.asarray(kinematics.chassis_rotation, dtype=float)
        velocity = rotation @ np.asarray(delta_m, dtype=float) / self.time_step_s

        jacobian = np.zeros((3, 3), dtype=float)
        step = 1.0e-4
        at_pose = kinematics.brush_point(*pose)
        for column in range(3):
            probe = list(pose)
            probe[column] += step
            jacobian[:, column] = (kinematics.brush_point(*probe) - at_pose) / step
        damping = 1.0e-6
        rates = jacobian.T @ np.linalg.solve(
            jacobian @ jacobian.T + damping * np.identity(3), velocity
        )
        return (
            _bounded(float(rates[0]), MAXIMUM_MAST_YAW_RADPS),
            _bounded(float(rates[1]), MAXIMUM_MAST_ELEVATION_RADPS),
            _bounded(float(rates[2]), MAXIMUM_MAST_EXTENSION_MPS),
        )

    def set_outrigger_anchor(self, engaged: bool) -> None:
        """Clamp or release the chassis for mast operation; never moves it.

        Engaging first retargets the weld to the chassis's current pose.
        """
        if engaged and not self._data.eq_active[self._anchor_eq_id]:
            position = capture_outrigger_anchor(self._mechanism, self._data)
            logger.info(
                "simulation.outrigger_anchor_captured",
                simulation_time_s=self.clock.now_s,
                chassis_position_m=[round(value, 4) for value in position],
            )
        self._data.eq_active[self._anchor_eq_id] = 1 if engaged else 0
        self._snapshot_cache = None

    def set_outrigger_lock(self, engaged: bool) -> None:
        """Lock or release both deployed legs; never moves the machine."""
        self.outrigger_lock.set(engaged)
        self._snapshot_cache = None

    def set_parking_brake(self, engaged: bool) -> None:
        """Engage a wheel hold brake for mast operation; never moves the base."""
        damping = 800.0 if engaged else 0.0
        for name in self.binding.wheel_dof_addresses:
            address = self.binding.wheel_dof_addresses[name]
            self._mechanism.dof_damping[address] = damping
        self._snapshot_cache = None

    def set_stabilizers(self, extension_m: float) -> None:
        """Setup action: deploy or retract the outriggers; never advances time."""
        self._stabilizer_target = max(0.0, min(0.3, extension_m))
        if self._stabilizer_target < OUTRIGGER_LOCK_INTERLOCK_M:
            self.set_outrigger_lock(False)
        self._apply_stabilizer_target()
        self._snapshot_cache = None

    # -- rendering ---------------------------------------------------------

    def render_rgb(
        self,
        camera: MuJoCoCamera,
        *,
        width: int = 640,
        height: int = 360,
        geom_groups: tuple[int, ...] = (),
    ) -> np.ndarray:
        """Render one frame through MuJoCo's OpenGL renderer.

        Active contacts are marked with MuJoCo's contact-point flag, so a review
        frame or a recording shows where the machine is touching. The marker is
        presentation only: it enters no mechanism description and changes no
        measurement. `geom_groups` turns on visual groups the scene does not
        show by default, such as the review plan's.
        """
        mujoco = native_mujoco()
        if self._renderer is None:
            self._renderer = mujoco.Renderer(self._mechanism, height, width)
            options = mujoco.MjvOption()
            options.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
            self._render_options = options
        if geom_groups:
            assert self._render_options is not None
            for group in geom_groups:
                self._render_options.geomgroup[group] = 1
        free = mujoco.MjvCamera()
        free.type = mujoco.mjtCamera.mjCAMERA_FREE
        free.lookat[:] = camera.lookat
        free.distance = camera.distance_m
        free.azimuth = camera.azimuth_deg
        free.elevation = camera.elevation_deg
        self._renderer.update_scene(self._data, free, self._render_options)
        return np.asarray(self._renderer.render()).copy()

    # -- internals ---------------------------------------------------------

    def _reset_data_to_spawn(self) -> None:
        mujoco = native_mujoco()
        mujoco.mj_resetData(self._mechanism, self._data)
        data = self._data
        base = self.binding.base_qpos_address
        data.qpos[base : base + 7] = [
            self.spawn.x_m,
            self.spawn.y_m,
            self.spawn.z_m,
            *spawn_quaternion(self.spawn),
        ]
        self._assign_joint("mast_yaw", self.spawn.mast_yaw_rad)
        self._assign_joint("mast_elevation", self.spawn.mast_elevation_rad)
        assign_extension(self._mechanism, self._data, self.spawn.mast_extension_m)
        self._mast_section_targets = extension_section_targets(
            self.spawn.mast_extension_m
        )
        self._assign_joint("stabilizer_left", self.spawn.stabilizer_m)
        self._assign_joint("stabilizer_right", self.spawn.stabilizer_m)

        self._assign_joint("elevated_camera_extension", 0.0)
        mujoco.mj_forward(self._mechanism, self._data)
        self._wheel_setpoint = (0.0, 0.0)
        self._wheel_target = (0.0, 0.0)
        self._set_wheel_targets(0.0, 0.0)
        self._apply_mast_target()
        self._apply_stabilizer_target()
        limit_mast_hinges(self._mechanism, self._data, self._mast_stations)
        self.clock.reset()
        self.set_outrigger_lock(False)
        for _ in range(SETTLE_TICKS * SUBSTEPS_PER_TICK):
            mujoco.mj_step(self._mechanism, self._data)
        mujoco.mj_forward(self._mechanism, self._data)
        if self.spawn.stabilizer_m >= OUTRIGGER_LOCK_INTERLOCK_M:
            self.set_outrigger_lock(True)
        self.tilt_filter.update(
            self._sensor_vector(SensorId.CHASSIS_IMU_ACCELEROMETER),
            self._sensor_vector(SensorId.CHASSIS_IMU_GYROSCOPE),
            observed_at_s=self.clock.now_s,
            dt_s=0.0,
        )
        # A settled free base reads a fraction of a millimetre below zero on the
        # telescope; that is what the mechanism does, not what it was told to do.
        self._mast_pose.reset(self._measured_mast())
        self._last_head_position = np.asarray(
            self._data.xpos[self.binding.cleaning_head_body_id], dtype=float
        )
        self._last_head_time_s = 0.0
        self._head_speed_m_s = None
        self._snapshot_cache = None

    def _sensor_vector(self, sensor_id: SensorId) -> np.ndarray:
        """Return one three-axis sensor's current reading."""
        address = self.binding.imu_sensor_addresses[sensor_id]
        return np.asarray(self._data.sensordata[address : address + 3], dtype=float)

    def _assign_joint(self, name: str, value: float) -> None:
        joint = self._mechanism.joint(name)
        self._data.qpos[int(joint.qposadr[0])] = value

    def _measured_mast(self) -> tuple[float, float, float]:
        return measured_mast(self.binding, self._data)

    def _request_wheel_velocities(
        self, linear_mps: float, angular_radps: float
    ) -> None:
        """Store the bounded drive target; the step ramp applies it."""
        self._wheel_setpoint = (
            linear_mps - angular_radps * WHEEL_HALF_TRACK_M,
            linear_mps + angular_radps * WHEEL_HALF_TRACK_M,
        )

    def _ramp_wheel_targets(self) -> None:
        """Walk the rear-pair target toward its setpoint at the wheel bound."""
        left, right = self._wheel_target
        setpoint_left, setpoint_right = self._wheel_setpoint
        maximum_step = WHEEL_ACCELERATION_MPS2 * CONTROL_TICK_S
        self._wheel_target = (
            _toward(left, setpoint_left, maximum_step),
            _toward(right, setpoint_right, maximum_step),
        )
        self._set_wheel_targets(*self._wheel_target)

    def _set_wheel_targets(self, left_mps: float, right_mps: float) -> None:
        """Write the rear-pair ground speeds; the front pair is a caster."""
        for name, speed in zip(DRIVEN_WHEEL_JOINTS, (left_mps, right_mps), strict=True):
            self._data.ctrl[self._mechanism.actuator(name).id] = (
                WHEEL_DIRECTION * speed / WHEEL_RADIUS_M
            )

    def _apply_mast_target(self) -> None:
        yaw, elevation, extension = self._mast_pose.applied
        extension = max(0.0, min(MAST_EXTENSION_TOTAL_MAX_M, extension))
        ctrl = self._data.ctrl
        ctrl[self._actuator_id("mast_yaw")] = yaw
        ctrl[self._actuator_id("mast_elevation")] = elevation
        measured = tuple(
            float(self._data.qpos[int(self._mechanism.joint(name).qposadr[0])])
            for name in MAST_EXTENSION_JOINTS
        )
        self._mast_section_targets = sequenced_extension_section_targets(
            extension,
            measured=measured,
            held=self._mast_section_targets,
        )
        for name, target in zip(
            MAST_EXTENSION_JOINTS, self._mast_section_targets, strict=True
        ):
            actuator_id = self._actuator_id(name)
            if actuator_id >= 0:
                ctrl[actuator_id] = target

    def _apply_stabilizer_target(self) -> None:
        for name in ("stabilizer_left", "stabilizer_right"):
            actuator_id = self._actuator_id(name)
            if actuator_id >= 0:
                self._data.ctrl[actuator_id] = self._stabilizer_target

    def _actuator_id(self, name: str) -> int:
        actuator = self._mechanism.actuator(name)
        return -1 if actuator is None else int(actuator.id)

    def _advance_mast_pose(self) -> None:
        """Advance the applied mast pose one tick and write it to the servos."""
        self._mast_pose.advance(self._measured_mast())
        self._apply_mast_target()

    def mast_setpoint(self) -> tuple[float, float, float]:
        """Return the pose the actuators are chasing.

        A position actuator command installs a target; this pose walks toward it
        at the axis rates, one control tick at a time, so it lags a new actuator
        command. A velocity actuator command is integrated into it. It never
        leads the measured joints by more than the actuator command lead, and an
        axis released or reversed at that lead is re-based onto the measurement.
        """
        return self._mast_pose.applied

    def mast_setpoint_reached(self) -> bool:
        """Whether the measured joints have arrived at the commanded pose.

        A blocked axis is never reached: the move is refused rather than
        counted as made. The tolerance per axis is the loaded servo's own
        standing error, not the setpoint's ramp.
        """
        return self._mast_pose.reached(self._measured_mast())

    def _contact_channels(self) -> dict[SensorId, bool]:
        active: set[int] = set()
        for index in range(int(self._data.ncon)):
            contact = self._data.contact[index]
            active.add(int(contact.geom1))
            active.add(int(contact.geom2))
        return {
            sensor_id: bool(geom_ids & active)
            for sensor_id, geom_ids in self.binding.contact_geom_ids.items()
        }

    def _brush_compressions(self) -> tuple[float | None, float | None]:
        """Return the bed's mean and deepest tuft compression.

        The mean is the bed average; the deepest is what a pane actually feels,
        and a bed loaded on one edge reports a near-zero mean.
        """
        addresses = self.binding.brush_tuft_qpos_addresses
        if not addresses:
            return None, None
        displacements = [
            max(0.0, -float(self._data.qpos[address])) for address in addresses
        ]
        return float(np.mean(displacements)), float(max(displacements))

    def _mast_deflection(
        self,
    ) -> tuple[tuple[float, float, float] | None, float | None, float | None]:
        if self.binding.mast_pivot_body_id < 0:
            return None, None, None
        pivot = np.asarray(
            self._data.xpos[self.binding.mast_pivot_body_id], dtype=float
        )
        head = np.asarray(
            self._data.xpos[self.binding.cleaning_head_body_id], dtype=float
        )
        rotation = np.asarray(
            self._data.xmat[self.binding.mast_pivot_body_id], dtype=float
        ).reshape(3, 3)
        axis = rotation[:, 2]
        length = float(np.linalg.norm(head - pivot))
        rigid_tip = pivot + axis * length
        deflection = head - rigid_tip
        magnitude = float(np.linalg.norm(deflection))
        curvature: float | None = None
        addresses = self.binding.beam_hinge_qpos_addresses
        segment_lengths = self.binding.beam_hinge_segment_lengths_m
        if addresses and segment_lengths:
            angles = [abs(float(self._data.qpos[address])) for address in addresses]
            curvature = max(angle / max(segment_lengths[0], 1.0e-6) for angle in angles)
        return (
            (float(deflection[0]), float(deflection[1]), float(deflection[2])),
            magnitude,
            curvature,
        )

    def _mast_limit_failure(
        self, yaw: float, elevation: float, extension: float
    ) -> SimulationFault | None:
        checks = (
            (ActuatorId.MAST_YAW, yaw, self.binding.joints[ActuatorId.MAST_YAW].limits),
            (
                ActuatorId.MAST_ELEVATION,
                elevation,
                self.binding.joints[ActuatorId.MAST_ELEVATION].limits,
            ),
            (
                ActuatorId.MAST_EXTENSION,
                extension,
                self.binding.joints[ActuatorId.MAST_EXTENSION].limits
                if ActuatorId.MAST_EXTENSION in self.binding.joints
                else (MAST_EXTENSION_MIN_M, MAST_EXTENSION_MAX_M),
            ),
        )
        for semantic_id, value, (lower, upper) in checks:
            if not isfinite(value) or value < lower - 1.0e-9 or value > upper + 1.0e-9:
                return SimulationFault(
                    code=SimulationFaultCode.JOINT_LIMIT,
                    simulation_time_s=self.clock.now_s,
                    semantic_id=semantic_id,
                    detail=f"target {value:.4f} outside [{lower:.4f}, {upper:.4f}]",
                )
        return None

    def _reject_drive(
        self, actuator_command: DriveVelocityActuatorCommand, detail: str
    ) -> DriveActuatorCommandResult:
        failure = SimulationFault(
            code=SimulationFaultCode.ACTUATOR_LIMIT,
            simulation_time_s=self.clock.now_s,
            semantic_id=ActuatorId.CHASSIS_LINEAR,
            detail=detail,
        )
        self._faults.append(failure)
        self._wheel_setpoint = (0.0, 0.0)
        self._wheel_target = (0.0, 0.0)
        self._set_wheel_targets(0.0, 0.0)
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.now_s,
            applied_linear_velocity_mps=0.0,
            applied_angular_velocity_radps=0.0,
            status=ActuatorCommandResultStatus.REJECTED,
            failure_reason=failure.code,
        )


def _toward(current: float, target: float, maximum_step: float) -> float:
    """Return the next value on the way to `target`, at most one step away."""
    difference = target - current
    if abs(difference) <= maximum_step:
        return target
    return current + copysign(maximum_step, difference)


def build_mujoco_backend(
    *,
    scene: ResidentialSceneSpec | None = None,
    spawn: MuJoCoSpawn | None = None,
    seed: int = 0,
    robot_options: RobotBuildOptions | None = None,
    brush: BrushParameters | None = None,
    elastic_mast: ElasticMastParameters | None = None,
    review_boxes: tuple[ReviewBox, ...] = (),
) -> MuJoCoBackend:
    """Build the robot and, optionally, a generated scene into one backend.

    `review_boxes` are compiled into the scene in `REVIEW_GEOM_GROUP` so the
    viewer's own Rendering panel shows and hides them. They never collide: the
    boxes carry no contact of their own.
    """
    robot = build_robot_spec(robot_options, brush=brush)
    spec = robot.spec
    add_lighting(spec)
    add_outrigger_anchor(spec)
    add_outrigger_locks(spec)
    add_review_boxes(spec, review_boxes)
    if scene is not None:
        scene_build = add_scene(spec, scene)
        resolved_spawn = spawn or MuJoCoSpawn.for_scene(scene)
        scene_stats = scene_build.stats
        resolved_seed = seed if seed else scene.seed
    else:
        _add_flat_ground(spec)
        resolved_spawn = spawn or MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=BASE_CLEARANCE_M)
        scene_stats = MuJoCoSceneStats(
            scene_id="flat-ground",
            seed=seed,
            scene_object_count=1,
            static_geom_count=1,
            dynamic_body_count=0,
            visual_geom_count=0,
            terrain_region_count=1,
            mesh_count=0,
            body_count=0,
            geom_count=0,
            degree_of_freedom_count=0,
            compile_seconds=0.0,
        )
        resolved_seed = seed
    _set_free_base_reference(spec, resolved_spawn)
    return MuJoCoBackend(
        spec=spec,
        spawn=resolved_spawn,
        seed=resolved_seed,
        brush_parameters=brush or BrushParameters(),
        brush_representation=(
            robot_options.brush_representation
            if robot_options is not None
            else BrushRepresentation.TUFT_ARRAY
        ),
        mast_representation=robot.mast_representation,
        scene_stats=scene_stats,
        elastic_mast=elastic_mast or ElasticMastParameters(),
    )


def _set_free_base_reference(spec: Any, spawn: MuJoCoSpawn) -> None:
    """Make the compiled rest pose the spawn, so the outrigger weld anchors there."""
    chassis = spec.body("chassis")
    chassis.pos = [spawn.x_m, spawn.y_m, spawn.z_m]
    chassis.quat = list(spawn_quaternion(spawn))


def add_lighting(spec: Any) -> None:
    """One directional sun plus a soft headlight, independent of the renderer."""
    sun = spec.worldbody.add_light(
        name="sun",
        pos=[0.0, 0.0, 12.0],
        dir=[-0.35, 0.35, -1.0],
        diffuse=[0.9, 0.9, 0.85],
        specular=[0.15, 0.15, 0.15],
        castshadow=True,
    )
    sun.type = native_mujoco().mjtLightType.mjLIGHT_DIRECTIONAL
    spec.visual.headlight.ambient = [0.35, 0.35, 0.35]
    spec.visual.headlight.diffuse = [0.45, 0.45, 0.45]
    spec.visual.headlight.specular = [0.05, 0.05, 0.05]


def _add_flat_ground(spec: Any) -> None:
    mujoco = native_mujoco()
    spec.worldbody.add_geom(
        name="terrain",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[40.0, 40.0, 0.1],
        rgba=[0.45, 0.42, 0.34, 1.0],
        contype=STATIC_CONTYPE,
        conaffinity=STATIC_CONAFFINITY,
    )


def _bounded(value: float, magnitude: float) -> float:
    """Clamp one rate to the declared axis limit, keeping its sign."""
    return max(-magnitude, min(magnitude, value))
