"""R5 binding of runtime commands to the accepted R2/R3 Genesis controllers."""

from collections.abc import Callable
from dataclasses import dataclass
from math import ceil, isfinite
from typing import Protocol, cast

from robot_cleaner.contracts.control.stability import WindProfile, sample_wind
from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    MOBILITY_HOLD_TARGETS,
    WHEEL_JOINT_NAMES,
    WheelDriveParameters,
)
from robot_cleaner.simulation.genesis.robot.manipulation.elastic_runtime import (
    GenesisRuntimeElasticMast,
)
from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    ArticulationParameters,
    AxisParameters,
    move_towards,
)
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastLoadCase,
    RuntimeElasticMastObservation,
)

MOBILITY_HOLD_TOLERANCES = {
    "mast_yaw": 0.01,
    "mast_elevation": 0.05,
    "mast_extension": 0.01,
    "mast_extension_stage_2": 0.01,
    "mast_extension_stage_3": 0.01,
    "mast_extension_stage_4": 0.01,
    "stabilizer_left": 0.015,
    "stabilizer_right": 0.015,
    "elevated_camera_extension": 0.01,
}


class MobilityHoldViolation(ValueError):
    """Measured parked-assembly state is outside its accepted drive tolerance."""

    def __init__(
        self,
        joint_name: str,
        *,
        measured: float,
        target: float,
        tolerance: float,
    ) -> None:
        self.joint_name = joint_name
        self.measured = measured
        self.target = target
        self.tolerance = tolerance
        error = measured - target
        super().__init__(
            "drive requires measured mobility hold: "
            f"joint={joint_name}, measured={measured:.9f}, target={target:.9f}, "
            f"error={error:+.9f}, tolerance={tolerance:.9f}"
        )


CLEANING_HEAD_LINK_NAME = "cleaning_head"

SPRAY_AXIS_IN_HEAD = (1.0, 0.0, 0.0)
"""Nozzle spray direction in `cleaning_head` local coordinates.

The brush tufts and spray face project along the head's local `+X` toward the
glass, so the reaction thrust acts along `-X`, pushing the robot off the pane.
"""


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _TensorLike(Protocol):
    def detach(self) -> "_TensorLike": ...

    def cpu(self) -> "_TensorLike": ...

    def tolist(self) -> object: ...


class _Geom(Protocol):
    def set_friction(self, friction: float) -> None: ...


class _Link(Protocol):
    name: str
    idx: int
    geoms: tuple[_Geom, ...] | list[_Geom]


class _RigidSolver(Protocol):
    def apply_links_external_force(
        self,
        force: list[list[float]],
        links_idx: list[int],
        *,
        local: bool,
    ) -> None: ...


class _Robot(Protocol):
    joints: tuple[_Joint, ...] | list[_Joint]
    links: tuple[_Link, ...] | list[_Link]
    solver: _RigidSolver

    def get_dofs_position(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_dofs_control_force(self, dofs_idx_local: list[int]) -> _TensorLike: ...

    def get_dofs_force(self, dofs_idx_local: list[int]) -> _TensorLike: ...

    def set_dofs_kp(self, kp: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_kv(self, kv: list[float], dofs_idx_local: list[int]) -> None: ...

    def set_dofs_force_range(
        self, lower: list[float], upper: list[float], dofs_idx_local: list[int]
    ) -> None: ...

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


@dataclass(frozen=True)
class MastExecutionOutcome:
    """Measured terminal state of one synchronous bounded mast request."""

    completed: bool
    failure_reason: str | None = None


@dataclass(frozen=True)
class GenesisMechanismObservation:
    """One coherent post-step DOF sample shared by safety and observation."""

    dof_positions: tuple[float, ...]
    dof_velocities: tuple[float, ...]
    elastic_mast: RuntimeElasticMastObservation


class GenesisRuntimeMechanisms:
    """Own persistent wheel targets and bounded articulation servo trajectories."""

    def __init__(
        self,
        robot: _Robot,
        ground: _Robot,
        *,
        time_step_s: float,
        mobility_hold_velocity_gain: float = 50.0,
    ) -> None:
        self.wheel_parameters = WheelDriveParameters(
            timestep_s=time_step_s,
            hold_velocity_gain=mobility_hold_velocity_gain,
        )
        self.articulation_parameters = ArticulationParameters(timestep_s=time_step_s)
        self._robot = robot
        self._joints = {joint.name: joint for joint in robot.joints}
        self._links = {link.name: link for link in robot.links}
        self._wheel_indices = [
            self._single_dof_index(name) for name in WHEEL_JOINT_NAMES
        ]
        self._mobility_hold_indices = [
            self._single_dof_index(name) for name, _ in MOBILITY_HOLD_TARGETS
        ]
        self._mobility_hold_targets = [target for _, target in MOBILITY_HOLD_TARGETS]
        self._axis_indices = {
            axis.name: [self._single_dof_index(name) for name in axis.joint_names]
            for axis in self.articulation_parameters.axes
        }
        self._axis_actuator_indices = {
            axis.name: [
                self._single_dof_index(name) for name in axis.actuator_joint_names
            ]
            for axis in self.articulation_parameters.axes
        }
        self._axis_targets = {
            axis.name: axis.home for axis in self.articulation_parameters.axes
        }
        self._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._applied_wheel_targets: tuple[float, float, float, float] | None = None
        self._applied_axis_targets: tuple[float, ...] | None = None
        self._mast_velocities = {axis.name: 0.0 for axis in self._mast_axes}
        self._wind_profile: WindProfile | None = None
        self._water_thrust_n = 0.0
        self._cleaning_head_index = self._links[CLEANING_HEAD_LINK_NAME].idx
        self._configure_controllers(ground)
        self._elastic_mast = GenesisRuntimeElasticMast(robot)

    @property
    def drive_revision(self) -> str:
        return self.wheel_parameters.revision

    @property
    def articulation_revision(self) -> str:
        return self.articulation_parameters.revision

    @property
    def elastic_mast_revision(self) -> str:
        return self._elastic_mast.revision

    @property
    def elastic_mast_dof_count(self) -> int:
        return self._elastic_mast.dof_count

    @property
    def elastic_fault_confirmation_s(self) -> float:
        return self._elastic_mast.parameters.excessive_deflection_confirmation_s

    @property
    def desired_wheel_targets(self) -> tuple[float, float, float, float]:
        return self._desired_wheel_targets

    def reset(self, *, cleaning_pose: bool) -> None:
        """Apply the only allowed direct reset fixture and arm persistent targets."""
        elevation = (
            0.08 if cleaning_pose else dict(MOBILITY_HOLD_TARGETS)["mast_elevation"]
        )
        self._axis_targets = {
            axis.name: axis.home for axis in self.articulation_parameters.axes
        }
        if cleaning_pose:
            self._axis_targets["elevation"] = elevation
            self._axis_targets["stabilizers"] = (
                self.articulation_parameters.stabilizer_support_target_m
            )
        else:
            mobility_targets = dict(MOBILITY_HOLD_TARGETS)
            self._axis_targets.update(
                yaw=mobility_targets["mast_yaw"],
                elevation=mobility_targets["mast_elevation"],
                extension=sum(
                    mobility_targets[name]
                    for name in self.articulation_parameters.extension.joint_names
                ),
                stabilizers=mobility_targets["stabilizer_left"],
            )
        if cleaning_pose:
            self._configure_articulation_controllers()
        else:
            self._configure_mobility_hold_controller()
        for axis in self.articulation_parameters.axes:
            indices = self._axis_indices[axis.name]
            targets = list(axis.physical_targets(self._axis_targets[axis.name]))
            if cleaning_pose:
                self._robot.set_dofs_position(
                    targets, dofs_idx_local=indices, zero_velocity=True
                )
            self._robot.control_dofs_position(
                list(axis.actuator_targets(self._axis_targets[axis.name])),
                dofs_idx_local=self._axis_actuator_indices[axis.name],
            )
        self._applied_axis_targets = self._axis_target_snapshot()
        camera_index = self._single_dof_index("elevated_camera_extension")
        if cleaning_pose:
            self._robot.set_dofs_position(
                [0.0], dofs_idx_local=[camera_index], zero_velocity=True
            )
        self._robot.control_dofs_position([0.0], dofs_idx_local=[camera_index])
        self._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._mast_velocities = {axis.name: 0.0 for axis in self._mast_axes}
        self._command_wheels(self._current_wheel_targets, force=True)
        self._elastic_mast.set_reference_load(None)
        self._elastic_mast.prepare_step(
            self._semantic_position(self.articulation_parameters.extension)
        )

    def set_drive_target(
        self, *, linear_velocity_mps: float, angular_velocity_rad_s: float
    ) -> None:
        """Install a wheel-derived target that remains active across later steps."""
        self._require_mobility_hold()
        self._configure_mobility_hold_controller()
        self._robot.control_dofs_position(
            self._mobility_hold_targets, dofs_idx_local=self._mobility_hold_indices
        )
        self._applied_axis_targets = None
        self._desired_wheel_targets = self._wheel_targets(
            linear_velocity_mps, angular_velocity_rad_s
        )
        self._mast_velocities = {axis.name: 0.0 for axis in self._mast_axes}

    def set_mast_velocity_target(
        self,
        *,
        yaw_velocity_rad_s: float,
        elevation_velocity_rad_s: float,
        extension_velocity_m_s: float,
    ) -> None:
        """Install bounded mast velocities that persist until replaced or halted."""
        requested = {
            "yaw": yaw_velocity_rad_s,
            "elevation": elevation_velocity_rad_s,
            "extension": extension_velocity_m_s,
        }
        for axis in self._mast_axes:
            velocity = requested[axis.name]
            if abs(velocity) > axis.maximum_velocity:
                raise ValueError(
                    f"{axis.name} velocity {velocity} exceeds {axis.maximum_velocity}"
                )
        self._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._command_wheels(self._current_wheel_targets, force=True)
        self._configure_articulation_controllers()
        self._axis_targets["stabilizers"] = (
            self.articulation_parameters.stabilizer_support_target_m
        )
        self._mast_velocities = requested

    @property
    def water_thrust_n(self) -> float:
        """Return the nozzle reaction magnitude currently applied each step."""
        return self._water_thrust_n

    def set_water_thrust(self, thrust_n: float) -> None:
        """Install the sustained nozzle reaction applied while water flows."""
        if not isfinite(thrust_n) or thrust_n < 0.0:
            raise ValueError("water reaction thrust must be finite and non-negative")
        self._water_thrust_n = thrust_n

    def _apply_water_thrust(self) -> None:
        """Re-apply the nozzle reaction, which Genesis clears every step."""
        if self._water_thrust_n == 0.0:
            return
        force = [-axis * self._water_thrust_n for axis in SPRAY_AXIS_IN_HEAD]
        self._robot.solver.apply_links_external_force(
            [force],
            [self._cleaning_head_index],
            local=True,
        )

    def prepare_step(self, *, simulation_time_s: float) -> None:
        """Ramp wheel targets by the accepted R2 acceleration bound before stepping."""
        delta = (
            self.wheel_parameters.maximum_wheel_acceleration_rad_s2
            * self.wheel_parameters.timestep_s
        )
        self._current_wheel_targets = tuple(
            move_towards(current, desired, delta)
            for current, desired in zip(
                self._current_wheel_targets,
                self._desired_wheel_targets,
                strict=True,
            )
        )
        self._command_wheels(self._current_wheel_targets)
        self._advance_mast_velocity_targets()
        self._command_all_axes()
        self._apply_water_thrust()
        wind_force = (
            (0.0, 0.0)
            if self._wind_profile is None
            else sample_wind(self._wind_profile, simulation_time_s)
        )
        self._elastic_mast.prepare_step(
            self._semantic_position(self.articulation_parameters.extension),
            wind_force_robot_n=wind_force,
            mast_yaw_rad=self._semantic_position(self.articulation_parameters.yaw),
            elevation_tilt_rad=self._semantic_position(
                self.articulation_parameters.elevation
            ),
        )

    def _elastic_head_is_quiet(self, residual_speed_m_s: float) -> bool:
        """Whether the compliant head has stopped moving, not just the joints."""
        observation = self.observe_elastic_mast(simulation_time_s=0.0)
        speed_m_s = observation.estimated_head_speed_m_s
        return speed_m_s is None or speed_m_s <= residual_speed_m_s

    def observe_elastic_mast(
        self, *, simulation_time_s: float
    ) -> RuntimeElasticMastObservation:
        """Expose aggregate passive mechanics without Genesis-local indexes."""
        return self.observe_state(simulation_time_s=simulation_time_s).elastic_mast

    def observe_state(self, *, simulation_time_s: float) -> GenesisMechanismObservation:
        """Read each DOF tensor once for safety and downstream observation reuse."""
        positions = tuple(_float_list(self._robot.get_dofs_position()))
        velocities = tuple(_float_list(self._robot.get_dofs_velocity()))
        extension_axis = self.articulation_parameters.extension
        extension_m = extension_axis.semantic_position(
            tuple(positions[index] for index in self._axis_indices[extension_axis.name])
        )
        elastic_mast = self._elastic_mast.observe_from_state(
            simulation_time_s=simulation_time_s,
            extension_m=extension_m,
            positions=positions,
            velocities=velocities,
        )
        return GenesisMechanismObservation(
            dof_positions=positions,
            dof_velocities=velocities,
            elastic_mast=elastic_mast,
        )

    def set_elastic_reference_load(self, load_case: ElasticMastLoadCase | None) -> None:
        """Install the bounded R5E diagnostic load used by acceptance evidence."""
        self._elastic_mast.set_reference_load(load_case)

    def set_wind_profile(self, profile: WindProfile | None) -> None:
        """Use the same deterministic wind profile as the stability boundary."""
        self._wind_profile = profile

    def execute_mast(
        self,
        *,
        yaw_rad: float,
        elevation_rad: float,
        extension_m: float,
        step_once: Callable[[], None],
    ) -> MastExecutionOutcome:
        """Deploy supports and run accepted bounded servos to a measured terminal pose."""
        self._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._mast_velocities = {axis.name: 0.0 for axis in self._mast_axes}
        self._command_wheels(self._current_wheel_targets, force=True)
        self._configure_articulation_controllers()
        if self._is_mobility_hold(yaw_rad, elevation_rad, extension_m):
            requests = (
                (self.articulation_parameters.extension, extension_m),
                (self.articulation_parameters.elevation, elevation_rad),
                (self.articulation_parameters.yaw, yaw_rad),
                (
                    self.articulation_parameters.stabilizers,
                    self.articulation_parameters.stabilizers.home,
                ),
            )
        else:
            requests = (
                (
                    self.articulation_parameters.stabilizers,
                    self.articulation_parameters.stabilizer_support_target_m,
                ),
                (self.articulation_parameters.yaw, yaw_rad),
                (self.articulation_parameters.elevation, elevation_rad),
                (self.articulation_parameters.extension, extension_m),
                # Mast loading can displace a support after its initial deploy.
                # Re-settle both physical feet at the final mast pose rather than
                # accepting only the pre-load deployment measurement.
                (
                    self.articulation_parameters.stabilizers,
                    self.articulation_parameters.stabilizer_support_target_m,
                ),
            )
        for axis, target in requests:
            outcome = self._execute_axis(axis, target, step_once)
            if not outcome.completed:
                self.halt()
                return outcome
        outcome = self._confirm_terminal_axes(requests, step_once)
        if not outcome.completed:
            self.halt()
        return outcome

    def _confirm_terminal_axes(
        self,
        requests: tuple[tuple[AxisParameters, float], ...],
        step_once: Callable[[], None],
    ) -> MastExecutionOutcome:
        """Settle every requested axis together before reporting success.

        The joints settling is not the same as the machine settling. The elastic
        boom lags its own joints, so at long extension every axis can be inside
        `axis.tolerance` and under `axis.residual_speed` while the head is still
        travelling at 15.7 mm/s. Reporting success there hands the caller a
        transient: measured on the upper-storey pose the head read 2.78 deg of tilt
        against 9.45 deg commanded when sampled immediately, and 8.47 deg -- within
        1 deg -- once allowed ~200 steps to converge. The cleaning workflow saw the
        transient as hundreds of millimetres of tracking error and spent its whole
        correction budget chasing a target that was still moving.

        So also require the elastic head to be quiet, using the beam's own
        `residual_speed_m_s` that `elastic_evaluation` already enforces. The ground
        floor is unaffected: at short extension deflection is under a millimetre and
        the head is quiet as soon as the joints are.
        """
        maximum_steps = max(
            ceil(axis.timeout_s / self.articulation_parameters.timestep_s)
            for axis, _ in requests
        )
        elastic_residual_speed_m_s = (
            self._elastic_mast.parameters.beam.residual_speed_m_s
        )
        for _ in range(maximum_steps):
            if all(
                abs(self._semantic_position(axis) - requested) <= axis.tolerance
                and self._semantic_speed(axis) <= axis.residual_speed
                for axis, requested in requests
            ) and self._elastic_head_is_quiet(elastic_residual_speed_m_s):
                return MastExecutionOutcome(completed=True)
            self._command_all_axes()
            step_once()
        terminal = tuple(
            (
                axis.name,
                requested,
                self._semantic_position(axis),
                self._semantic_speed(axis),
            )
            for axis, requested in requests
        )
        return MastExecutionOutcome(
            completed=False,
            failure_reason=f"mast terminal pose did not settle: axes={terminal!r}",
        )

    def _is_mobility_hold(
        self, yaw_rad: float, elevation_rad: float, extension_m: float
    ) -> bool:
        targets = dict(MOBILITY_HOLD_TARGETS)
        semantic_targets = (
            (self.articulation_parameters.yaw, yaw_rad, targets["mast_yaw"]),
            (
                self.articulation_parameters.elevation,
                elevation_rad,
                targets["mast_elevation"],
            ),
            (
                self.articulation_parameters.extension,
                extension_m,
                sum(
                    targets[name]
                    for name in self.articulation_parameters.extension.joint_names
                ),
            ),
        )
        return all(
            abs(requested - mobility_target) <= axis.tolerance
            for axis, requested, mobility_target in semantic_targets
        )

    def halt(self) -> None:
        """Zero wheel targets and hold every articulation axis at its measured pose."""
        self._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
        self._mast_velocities = {axis.name: 0.0 for axis in self._mast_axes}
        self._command_wheels(self._current_wheel_targets, force=True)
        positions = _float_list(self._robot.get_dofs_position())
        for axis in self.articulation_parameters.axes:
            indices = self._axis_indices[axis.name]
            measured = tuple(positions[index] for index in indices)
            self._axis_targets[axis.name] = axis.semantic_position(measured)
            self._robot.control_dofs_position(
                list(axis.measured_actuator_targets(measured)),
                dofs_idx_local=self._axis_actuator_indices[axis.name],
            )
        self._applied_axis_targets = self._axis_target_snapshot()

    @property
    def _mast_axes(self) -> tuple[AxisParameters, AxisParameters, AxisParameters]:
        return (
            self.articulation_parameters.yaw,
            self.articulation_parameters.elevation,
            self.articulation_parameters.extension,
        )

    def _advance_mast_velocity_targets(self) -> None:
        for axis in self._mast_axes:
            velocity = self._mast_velocities[axis.name]
            if velocity == 0.0:
                continue
            requested = self._axis_targets[axis.name] + (
                velocity * self.articulation_parameters.timestep_s
            )
            self._axis_targets[axis.name] = axis.controller_target(requested)

    def _execute_axis(
        self,
        axis: AxisParameters,
        requested_target: float,
        step_once: Callable[[], None],
    ) -> MastExecutionOutcome:
        if requested_target < axis.lower or requested_target > axis.upper:
            return MastExecutionOutcome(
                completed=False,
                failure_reason=(
                    f"{axis.name} target {requested_target} outside "
                    f"[{axis.lower}, {axis.upper}]"
                ),
            )
        setpoint = self._semantic_position(axis)
        target = axis.controller_target(requested_target)
        maximum_steps = ceil(axis.timeout_s / self.articulation_parameters.timestep_s)
        for _ in range(maximum_steps):
            setpoint = move_towards(
                setpoint,
                target,
                axis.maximum_velocity * self.articulation_parameters.timestep_s,
            )
            self._axis_targets[axis.name] = setpoint
            step_once()
            if (
                setpoint == target
                and abs(self._semantic_position(axis) - requested_target)
                <= axis.tolerance
                and axis.physical_target_reached(
                    self._physical_positions(axis), requested_target
                )
                and self._semantic_speed(axis) <= axis.residual_speed
            ):
                return MastExecutionOutcome(completed=True)
        measured_position = self._semantic_position(axis)
        measured_speed = self._semantic_speed(axis)
        positions = _float_list(self._robot.get_dofs_position())
        measured_components = tuple(
            positions[index] for index in self._axis_indices[axis.name]
        )
        actuator_indices = self._axis_actuator_indices[axis.name]
        control_forces = tuple(
            _float_list(
                self._robot.get_dofs_control_force(dofs_idx_local=actuator_indices)
            )
        )
        internal_forces = tuple(
            _float_list(self._robot.get_dofs_force(dofs_idx_local=actuator_indices))
        )
        return MastExecutionOutcome(
            completed=False,
            failure_reason=(
                f"{axis.name} motion timed out: requested={requested_target:.6f}, "
                f"controller_target={target:.6f}, measured={measured_position:.6f}, "
                f"components={measured_components!r}, speed={measured_speed:.6f}"
                f", actuator_control_force={control_forces!r}, "
                f"actuator_internal_force={internal_forces!r}"
            ),
        )

    def _configure_controllers(self, ground: _Robot) -> None:
        count = len(self._wheel_indices)
        self._robot.set_dofs_kv(
            [self.wheel_parameters.wheel_velocity_gain] * count,
            dofs_idx_local=self._wheel_indices,
        )
        self._robot.set_dofs_force_range(
            [-self.wheel_parameters.wheel_torque_limit_nm] * count,
            [self.wheel_parameters.wheel_torque_limit_nm] * count,
            dofs_idx_local=self._wheel_indices,
        )
        for wheel_name in WHEEL_JOINT_NAMES:
            for geom in self._links[wheel_name].geoms:
                geom.set_friction(self.wheel_parameters.wheel_friction)
        for link in ground.links:
            for geom in link.geoms:
                geom.set_friction(self.wheel_parameters.ground_friction)

    def _configure_articulation_controllers(self) -> None:
        for axis in self.articulation_parameters.axes:
            indices = self._axis_actuator_indices[axis.name]
            self._robot.set_dofs_kp(
                [axis.position_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_kv(
                [axis.velocity_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_force_range(
                [-limit for limit in axis.force_limits],
                list(axis.force_limits),
                dofs_idx_local=indices,
            )

    def _configure_mobility_hold_controller(self) -> None:
        """Hold parked assemblies with their accepted articulation controllers."""
        self._robot.set_dofs_kp(
            [self.wheel_parameters.hold_position_gain]
            * len(self._mobility_hold_indices),
            dofs_idx_local=self._mobility_hold_indices,
        )
        self._robot.set_dofs_kv(
            [self.wheel_parameters.hold_velocity_gain]
            * len(self._mobility_hold_indices),
            dofs_idx_local=self._mobility_hold_indices,
        )
        for axis in self.articulation_parameters.axes:
            indices = self._axis_indices[axis.name]
            self._robot.set_dofs_kp(
                [axis.position_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_kv(
                [axis.velocity_gain] * len(indices), dofs_idx_local=indices
            )
            self._robot.set_dofs_force_range(
                [-limit for limit in axis.force_limits],
                list(axis.force_limits),
                dofs_idx_local=indices,
            )

    def _require_mobility_hold(self) -> None:
        positions = _float_list(self._robot.get_dofs_position())
        for (name, target), index in zip(
            MOBILITY_HOLD_TARGETS, self._mobility_hold_indices, strict=True
        ):
            measured = positions[index]
            tolerance = MOBILITY_HOLD_TOLERANCES[name]
            if abs(measured - target) > tolerance:
                raise MobilityHoldViolation(
                    name,
                    measured=measured,
                    target=target,
                    tolerance=tolerance,
                )

    def _command_all_axes(self, *, force: bool = False) -> None:
        """Write changed targets once; Genesis retains them across later steps."""
        snapshot = self._axis_target_snapshot()
        if not force and snapshot == self._applied_axis_targets:
            return
        targets: list[float] = []
        indices: list[int] = []
        for axis in self.articulation_parameters.axes:
            targets.extend(axis.actuator_targets(self._axis_targets[axis.name]))
            indices.extend(self._axis_actuator_indices[axis.name])
        self._robot.control_dofs_position(targets, dofs_idx_local=indices)
        self._applied_axis_targets = snapshot

    def _command_wheels(
        self,
        targets: tuple[float, float, float, float],
        *,
        force: bool = False,
    ) -> None:
        """Write changed targets once; Genesis retains them across later steps."""
        if not force and targets == self._applied_wheel_targets:
            return
        self._robot.control_dofs_velocity(
            list(targets), dofs_idx_local=self._wheel_indices
        )
        self._applied_wheel_targets = targets

    def _axis_target_snapshot(self) -> tuple[float, ...]:
        return tuple(
            self._axis_targets[axis.name] for axis in self.articulation_parameters.axes
        )

    def _wheel_targets(
        self, linear_velocity_mps: float, angular_velocity_rad_s: float
    ) -> tuple[float, float, float, float]:
        return self.wheel_parameters.wheel_targets(
            linear_velocity_mps=linear_velocity_mps,
            angular_velocity_rad_s=angular_velocity_rad_s,
        )

    def _semantic_position(self, axis: AxisParameters) -> float:
        positions = _float_list(self._robot.get_dofs_position())
        return axis.semantic_position(
            tuple(positions[index] for index in self._axis_indices[axis.name])
        )

    def _semantic_speed(self, axis: AxisParameters) -> float:
        velocities = _float_list(self._robot.get_dofs_velocity())
        return axis.semantic_speed(
            tuple(velocities[index] for index in self._axis_indices[axis.name])
        )

    def _physical_positions(self, axis: AxisParameters) -> tuple[float, ...]:
        positions = _float_list(self._robot.get_dofs_position())
        return tuple(positions[index] for index in self._axis_indices[axis.name])

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]


def _float_list(value: _TensorLike) -> list[float]:
    raw = value.detach().cpu().tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis tensor did not produce a list")
    return [float(item) for item in cast(list[float], raw)]
