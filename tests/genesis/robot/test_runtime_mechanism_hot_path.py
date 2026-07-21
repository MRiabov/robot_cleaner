"""Cheap call-boundary coverage for the Genesis mechanism step loop."""

from typing import cast

import pytest

from robot_cleaner.simulation.genesis.robot.actuation.mechanisms import (
    GenesisRuntimeMechanisms,
)
from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    MOBILITY_HOLD_TARGETS,
    WheelDriveParameters,
)
from robot_cleaner.simulation.genesis.robot.manipulation.elastic_runtime import (
    GenesisRuntimeElasticMast,
)
from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    ArticulationParameters,
)
from robot_cleaner.simulation.robot.elastic_mast import (
    ElasticMastLoadCase,
    RuntimeElasticMastObservation,
    RuntimeElasticMastParameters,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


class _Tensor:
    def __init__(self, values: list[float]) -> None:
        self._values = values

    def detach(self) -> "_Tensor":
        return self

    def cpu(self) -> "_Tensor":
        return self

    def tolist(self) -> list[float]:
        return list(self._values)


class _Robot:
    def __init__(self, positions: list[float]) -> None:
        self.positions = positions
        self.velocities = [0.0] * len(positions)
        self.position_reads = 0
        self.velocity_reads = 0
        self.position_commands: list[tuple[list[float], list[int]]] = []
        self.velocity_commands: list[tuple[list[float], list[int]]] = []
        self.force_commands: list[tuple[list[float], list[int]]] = []

    def get_dofs_position(self) -> _Tensor:
        self.position_reads += 1
        return _Tensor(self.positions)

    def get_dofs_velocity(self) -> _Tensor:
        self.velocity_reads += 1
        return _Tensor(self.velocities)

    def control_dofs_position(
        self, position: list[float], dofs_idx_local: list[int]
    ) -> None:
        self.position_commands.append((list(position), list(dofs_idx_local)))
        for index, value in zip(dofs_idx_local, position, strict=True):
            self.positions[index] = value

    def control_dofs_velocity(
        self, velocity: list[float], dofs_idx_local: list[int]
    ) -> None:
        self.velocity_commands.append((list(velocity), list(dofs_idx_local)))

    def control_dofs_force(
        self, force: list[float], *, dofs_idx_local: list[int]
    ) -> None:
        self.force_commands.append((list(force), list(dofs_idx_local)))

    def set_dofs_stiffness(
        self, stiffness: list[float], *, dofs_idx_local: list[int]
    ) -> None:
        del stiffness, dofs_idx_local

    def set_dofs_damping(
        self, damping: list[float], *, dofs_idx_local: list[int]
    ) -> None:
        del damping, dofs_idx_local


class _ElasticMast:
    def __init__(self) -> None:
        self.extensions: list[float] = []

    def prepare_step(self, extension_m: float) -> None:
        self.extensions.append(extension_m)

    def observe_from_state(
        self,
        *,
        simulation_time_s: float,
        extension_m: float,
        positions: tuple[float, ...],
        velocities: tuple[float, ...],
    ) -> RuntimeElasticMastObservation:
        del positions, velocities
        return RuntimeElasticMastObservation(
            revision="test",
            simulation_time_s=simulation_time_s,
            extension_m=extension_m,
            deflection_from_rigid_axis_m=(0.0, 0.0, 0.0),
            deflection_magnitude_m=0.0,
            maximum_reduced_curvature_rad_m=0.0,
            estimated_head_speed_m_s=0.0,
            state_valid=True,
        )


def _mechanisms() -> tuple[GenesisRuntimeMechanisms, _Robot]:
    mechanisms = cast(
        GenesisRuntimeMechanisms, object.__new__(GenesisRuntimeMechanisms)
    )
    mechanisms.wheel_parameters = WheelDriveParameters(timestep_s=0.002)
    mechanisms.articulation_parameters = ArticulationParameters(timestep_s=0.002)
    mechanisms._axis_indices = {
        "yaw": [0],
        "elevation": [1],
        "extension": [2, 3, 4, 5],
        "stabilizers": [6, 7],
    }
    mechanisms._wheel_indices = [8, 9, 10, 11]
    mechanisms._axis_targets = {
        axis.name: axis.home for axis in mechanisms.articulation_parameters.axes
    }
    extension_target = mechanisms._axis_targets["extension"] / 4.0
    robot = _Robot([0.0, 0.0, *([extension_target] * 4), 0.0, 0.0])
    mechanisms._robot = cast(object, robot)  # type: ignore[assignment]
    mechanisms._current_wheel_targets = (0.0, 0.0, 0.0, 0.0)
    mechanisms._desired_wheel_targets = (0.0, 0.0, 0.0, 0.0)
    mechanisms._applied_wheel_targets = mechanisms._current_wheel_targets
    mechanisms._applied_axis_targets = mechanisms._axis_target_snapshot()
    mechanisms._mast_velocities = {axis.name: 0.0 for axis in mechanisms._mast_axes}
    mechanisms._elastic_mast = cast(object, _ElasticMast())  # type: ignore[assignment]
    return mechanisms, robot


def test_idle_step_does_not_rewrite_persistent_controller_targets() -> None:
    mechanisms, robot = _mechanisms()

    mechanisms.prepare_step()
    mechanisms.prepare_step()

    assert robot.position_commands == []
    assert robot.velocity_commands == []


def test_changed_articulation_targets_use_one_indexed_controller_write() -> None:
    mechanisms, robot = _mechanisms()
    mechanisms._axis_targets["yaw"] = 0.1

    mechanisms.prepare_step()
    mechanisms.prepare_step()

    assert robot.position_commands == [
        (
            [0.1, 0.0, 0.005, 0.005, 0.005, 0.005, 0.0, 0.0],
            [0, 1, 2, 3, 4, 5, 6, 7],
        )
    ]
    assert robot.velocity_commands == []


def test_controlled_recovery_restores_canonical_mobility_hold_targets() -> None:
    mechanisms, robot = _mechanisms()
    mechanisms._mobility_hold_indices = [*range(8), 12]
    mechanisms._mobility_hold_targets = [target for _, target in MOBILITY_HOLD_TARGETS]
    robot.positions.extend([0.0] * 5)
    robot.positions[12] = 0.1
    robot.positions[:8] = [0.1] * 8
    mechanisms._configure_mobility_hold_controller = lambda: None  # type: ignore[method-assign]

    mechanisms.restore_mobility_hold()

    assert robot.position_commands[-1] == (
        mechanisms._mobility_hold_targets,
        mechanisms._mobility_hold_indices,
    )
    assert mechanisms.mobility_hold_ready
    assert mechanisms.desired_wheel_targets == (0.0, 0.0, 0.0, 0.0)


def test_mast_axis_step_is_not_commanded_twice_before_physics() -> None:
    mechanisms, robot = _mechanisms()

    result = mechanisms._execute_axis(
        mechanisms.articulation_parameters.yaw,
        0.0006,
        mechanisms.prepare_step,
    )

    assert result.completed
    assert len(robot.position_commands) == 1


def test_mechanism_state_reads_each_dof_tensor_once() -> None:
    mechanisms, robot = _mechanisms()

    observation = mechanisms.observe_state(simulation_time_s=1.0)

    assert observation.elastic_mast.simulation_time_s == 1.0
    assert robot.position_reads == 1
    assert robot.velocity_reads == 1


def test_unchanged_elastic_load_is_not_rewritten_each_step() -> None:
    elastic_mast = cast(
        GenesisRuntimeElasticMast, object.__new__(GenesisRuntimeElasticMast)
    )
    robot = _Robot([0.0] * 10)
    elastic_mast.parameters = RuntimeElasticMastParameters()
    elastic_mast._robot = cast(object, robot)  # type: ignore[assignment]
    elastic_mast._indices = list(range(10))
    elastic_mast._load_case = None
    elastic_mast._last_extension_m = 0.0
    elastic_mast._last_generalized_load = (0.0,) * 10

    elastic_mast.prepare_step(0.0)
    elastic_mast.prepare_step(0.0)
    elastic_mast.set_reference_load(ElasticMastLoadCase(name="test"))
    elastic_mast.prepare_step(0.0)
    elastic_mast.prepare_step(0.0)

    assert len(robot.force_commands) == 1
