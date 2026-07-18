"""R5E passive elastic reduction attached to the articulated runtime robot."""

from collections.abc import Sequence
from math import cos, hypot, isfinite, sin
from typing import Protocol

from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    RuntimeElasticMastObservation,
    RuntimeElasticMastParameters,
    runtime_condensed_damping_nms_rad,
    runtime_condensed_stiffnesses_nm_rad,
    wind_force_in_mast_frame,
)

BEND_Y_JOINT_NAMES = tuple(f"mast_elastic_y_{index}" for index in range(5))
BEND_X_JOINT_NAMES = tuple(f"mast_elastic_x_{index}" for index in range(5))


class _Tensor(Protocol):
    def detach(self) -> "_Tensor": ...

    def cpu(self) -> "_Tensor": ...

    def tolist(self) -> object: ...


class _Joint(Protocol):
    name: str
    dofs_idx_local: tuple[int, ...] | list[int]


class _Robot(Protocol):
    joints: tuple[_Joint, ...] | list[_Joint]

    def get_dofs_position(self) -> _Tensor: ...

    def get_dofs_velocity(self) -> _Tensor: ...

    def set_dofs_stiffness(
        self, stiffness: list[float], *, dofs_idx_local: list[int]
    ) -> None: ...

    def set_dofs_damping(
        self, damping: list[float], *, dofs_idx_local: list[int]
    ) -> None: ...

    def set_dofs_force_range(
        self,
        lower: list[float],
        upper: list[float],
        *,
        dofs_idx_local: list[int],
    ) -> None: ...

    def control_dofs_force(
        self, force: list[float], *, dofs_idx_local: list[int]
    ) -> None: ...


class GenesisRuntimeElasticMast:
    """Update passive parameters and observe the fixed-topology R5E mast."""

    def __init__(
        self,
        robot: _Robot,
        parameters: RuntimeElasticMastParameters | None = None,
    ) -> None:
        self.parameters = parameters or RuntimeElasticMastParameters()
        self._robot = robot
        joints = {joint.name: joint for joint in robot.joints}
        self._y_indices = [
            self._single_index(joints, name) for name in BEND_Y_JOINT_NAMES
        ]
        self._x_indices = [
            self._single_index(joints, name) for name in BEND_X_JOINT_NAMES
        ]
        self._indices = [
            item
            for pair in zip(self._y_indices, self._x_indices, strict=True)
            for item in pair
        ]
        self._load_case: ElasticMastLoadCase | None = None
        self._wind_force_robot_n = (0.0, 0.0)
        self._wind_force_mast_n = (0.0, 0.0)
        self._last_extension_m: float | None = None
        self._last_generalized_load: tuple[float, ...] | None = None
        self._table = self._build_parameter_table()
        count = len(self._indices)
        robot.set_dofs_force_range(
            [-1000.0] * count, [1000.0] * count, dofs_idx_local=self._indices
        )
        self.prepare_step(0.0)

    @property
    def revision(self) -> str:
        return self.parameters.revision

    @property
    def dof_count(self) -> int:
        return len(self._indices)

    def set_reference_load(self, load_case: ElasticMastLoadCase | None) -> None:
        """Install a diagnostic load; normal runtime contact leaves this unset."""
        self._load_case = load_case

    def prepare_step(
        self,
        extension_m: float,
        *,
        wind_force_robot_n: tuple[float, float] = (0.0, 0.0),
        mast_yaw_rad: float = 0.0,
        elevation_tilt_rad: float = 0.0,
    ) -> None:
        """Update extension-dependent passive mechanics and diagnostic load."""
        extension_m = min(
            max(extension_m, 0.0), self.parameters.beam.maximum_extension_m
        )
        if (
            self._last_extension_m is None
            or abs(extension_m - self._last_extension_m)
            >= self.parameters.stiffness_update_tolerance_m
        ):
            stiffness, damping = self._interpolated_parameters(extension_m)
            doubled_stiffness = [item for value in stiffness for item in (value, value)]
            doubled_damping = [item for value in damping for item in (value, value)]
            self._robot.set_dofs_stiffness(
                doubled_stiffness, dofs_idx_local=self._indices
            )
            self._robot.set_dofs_damping(doubled_damping, dofs_idx_local=self._indices)
            self._last_extension_m = extension_m
        self._wind_force_robot_n = wind_force_robot_n
        self._wind_force_mast_n = wind_force_in_mast_frame(
            wind_force_robot_n,
            mast_yaw_rad=mast_yaw_rad,
            elevation_tilt_rad=elevation_tilt_rad,
        )
        generalized_load = tuple(self._generalized_load(extension_m))
        if generalized_load != self._last_generalized_load:
            self._robot.control_dofs_force(
                list(generalized_load), dofs_idx_local=self._indices
            )
            self._last_generalized_load = generalized_load

    def observe(
        self, *, simulation_time_s: float, extension_m: float
    ) -> RuntimeElasticMastObservation:
        """Return aggregate local deflection and bounded mechanics state."""
        positions = _float_list(self._robot.get_dofs_position())
        velocities = _float_list(self._robot.get_dofs_velocity())
        return self.observe_from_state(
            simulation_time_s=simulation_time_s,
            extension_m=extension_m,
            positions=positions,
            velocities=velocities,
        )

    def observe_from_state(
        self,
        *,
        simulation_time_s: float,
        extension_m: float,
        positions: Sequence[float],
        velocities: Sequence[float],
    ) -> RuntimeElasticMastObservation:
        """Reduce a caller-owned coherent DOF sample without another tensor read."""
        y_angles = [positions[index] for index in self._y_indices]
        x_angles = [positions[index] for index in self._x_indices]
        y_speeds = [velocities[index] for index in self._y_indices]
        x_speeds = [velocities[index] for index in self._x_indices]
        extension = min(max(extension_m, 0.0), self.parameters.beam.maximum_extension_m)
        deflection = _forward_deflection(y_angles, x_angles, extension)
        magnitude = hypot(deflection[0], deflection[1], deflection[2])
        reduced_span = (
            self.parameters.beam.contracted_length_m + extension
        ) / self.parameters.bend_station_count
        curvature = max(
            (abs(value) / reduced_span for value in (*y_angles, *x_angles)),
            default=0.0,
        )
        length = self.parameters.beam.contracted_length_m + extension
        travel = extension / (self.parameters.bend_station_count - 1)
        speed = sum(
            hypot(y_speed, x_speed) * (length - index * travel)
            for index, (y_speed, x_speed) in enumerate(
                zip(y_speeds, x_speeds, strict=True)
            )
        )
        finite = all(
            isfinite(value)
            for value in (
                *y_angles,
                *x_angles,
                *y_speeds,
                *x_speeds,
                *deflection,
                magnitude,
                curvature,
                speed,
            )
        )
        faults: list[ElasticMastFaultCode] = []
        if not finite:
            faults.append(ElasticMastFaultCode.INVALID_MECHANICS)
        if (
            magnitude > self.parameters.beam.maximum_head_deflection_m
            or curvature > self.parameters.beam.maximum_curvature_rad_m
        ):
            faults.append(ElasticMastFaultCode.EXCESSIVE_DEFLECTION)
        return RuntimeElasticMastObservation(
            revision=self.revision,
            simulation_time_s=simulation_time_s,
            extension_m=extension,
            deflection_from_rigid_axis_m=deflection,
            deflection_magnitude_m=magnitude,
            maximum_reduced_curvature_rad_m=curvature,
            estimated_head_speed_m_s=speed,
            applied_wind_force_robot_n=self._wind_force_robot_n,
            applied_wind_force_mast_n=self._wind_force_mast_n,
            state_valid=finite and not faults,
            faults=tuple(faults),
        )

    def _build_parameter_table(
        self,
    ) -> tuple[tuple[tuple[float, ...], tuple[float, ...]], ...]:
        intervals = self.parameters.stiffness_table_intervals
        table: list[tuple[tuple[float, ...], tuple[float, ...]]] = []
        for index in range(intervals + 1):
            extension = self.parameters.beam.maximum_extension_m * index / intervals
            stiffness = runtime_condensed_stiffnesses_nm_rad(
                self.parameters, extension_m=extension, integration_slices=256
            )
            damping = runtime_condensed_damping_nms_rad(
                self.parameters,
                extension_m=extension,
                stiffnesses_nm_rad=stiffness,
            )
            table.append((stiffness, damping))
        return tuple(table)

    def _interpolated_parameters(
        self, extension_m: float
    ) -> tuple[tuple[float, ...], tuple[float, ...]]:
        intervals = self.parameters.stiffness_table_intervals
        position = extension_m / self.parameters.beam.maximum_extension_m * intervals
        lower = min(int(position), intervals)
        upper = min(lower + 1, intervals)
        fraction = position - lower
        interpolated = tuple(
            tuple(
                left + (right - left) * fraction
                for left, right in zip(
                    self._table[lower][kind], self._table[upper][kind], strict=True
                )
            )
            for kind in range(2)
        )
        return interpolated[0], interpolated[1]

    def _generalized_load(self, extension_m: float) -> list[float]:
        if self._load_case is None and self._wind_force_mast_n == (0.0, 0.0):
            return [0.0] * len(self._indices)
        length = self.parameters.beam.contracted_length_m + extension_m
        travel = extension_m / (self.parameters.bend_station_count - 1)
        diagnostic_tip = (
            (0.0, 0.0) if self._load_case is None else self._load_case.tip_force_n
        )
        tip_x = diagnostic_tip[0] + self._wind_force_mast_n[0]
        tip_y = diagnostic_tip[1] + self._wind_force_mast_n[1]
        distributed_x, distributed_y = (
            (0.0, 0.0)
            if self._load_case is None
            else self._load_case.hose_drag_force_n_m
        )
        force: list[float] = []
        for index in range(self.parameters.bend_station_count):
            arm = length - index * travel
            torque_y = tip_x * arm + distributed_x * arm**2 / 2.0
            torque_x = -(tip_y * arm + distributed_y * arm**2 / 2.0)
            force.extend((torque_y, torque_x))
        return force

    @staticmethod
    def _single_index(joints: dict[str, _Joint], name: str) -> int:
        joint = joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing R5E joint {name}")
        return joint.dofs_idx_local[0]


def _forward_deflection(
    y_angles: list[float], x_angles: list[float], extension_m: float
) -> tuple[float, float, float]:
    count = len(y_angles)
    travel = extension_m / (count - 1)
    spans = (travel,) * (count - 1) + (1.5,)
    rotation = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    position = (0.0, 0.0, 0.0)
    for y_angle, x_angle, span in zip(y_angles, x_angles, spans, strict=True):
        rotation = _matmul(
            _matmul(rotation, _rotation_y(y_angle)), _rotation_x(x_angle)
        )
        direction = (rotation[0][2], rotation[1][2], rotation[2][2])
        position = tuple(
            value + span * component
            for value, component in zip(position, direction, strict=True)
        )
    rigid_length = 1.5 + extension_m
    return (position[0], position[1], position[2] - rigid_length)


def _rotation_x(angle: float) -> tuple[tuple[float, ...], ...]:
    return (
        (1.0, 0.0, 0.0),
        (0.0, cos(angle), -sin(angle)),
        (0.0, sin(angle), cos(angle)),
    )


def _rotation_y(angle: float) -> tuple[tuple[float, ...], ...]:
    return (
        (cos(angle), 0.0, sin(angle)),
        (0.0, 1.0, 0.0),
        (-sin(angle), 0.0, cos(angle)),
    )


def _matmul(
    left: tuple[tuple[float, ...], ...], right: tuple[tuple[float, ...], ...]
) -> tuple[tuple[float, ...], ...]:
    return tuple(
        tuple(
            sum(left[row][item] * right[item][column] for item in range(3))
            for column in range(3)
        )
        for row in range(3)
    )


def _float_list(value: _Tensor) -> list[float]:
    raw = value.detach().cpu().tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis tensor did not produce a list")
    return [float(item) for item in raw]
