"""Controller-aligned sensor sequence contracts without Genesis imports."""

from pathlib import Path
from typing import cast

import pytest

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    CommandResult,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.infrastructure.bindings.sensor_sequence import (
    ControllerCaptureAction,
    ControllerSensorEnvironment,
    execute_capture_action,
    validate_runtime_alignment,
    write_json_artifact,
)
from robot_cleaner.simulation.models import SimulationObservation


class FakeControllerEnvironment:
    faults: tuple[()] = ()

    def __init__(self) -> None:
        self.sequence_id = 0
        self.time_s = 0.0

    def observe(self) -> SimulationObservation:
        return _observation(self.sequence_id, self.time_s)

    def step(self, steps: int = 1) -> SimulationObservation:
        self.sequence_id += steps
        self.time_s += steps * 0.01
        return self.observe()

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        self.step()
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.time_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )


def test_capture_action_uses_controller_then_simulator_owned_steps() -> None:
    environment = FakeControllerEnvironment()
    command = DriveVelocityCommand(
        sequence_id=4,
        issued_at_s=0.0,
        linear_velocity_mps=0.08,
        angular_velocity_radps=0.0,
    )

    result, observation = execute_capture_action(
        cast(ControllerSensorEnvironment, environment),
        ControllerCaptureAction(actuator_command=command, post_command_steps=4),
    )

    assert result.command_sequence_id == command.sequence_id
    assert observation.sequence_id == 5
    assert observation.simulation_time_s == pytest.approx(0.05)
    validate_runtime_alignment(observation, command, result)


def test_alignment_rejects_result_from_future() -> None:
    command = DriveVelocityCommand(
        sequence_id=1,
        issued_at_s=0.0,
        linear_velocity_mps=0.0,
        angular_velocity_radps=0.0,
    )
    result = CommandResult(
        command_sequence_id=1,
        completed_at_s=0.2,
        applied_linear_velocity_mps=0.0,
        applied_angular_velocity_radps=0.0,
    )

    with pytest.raises(ValueError, match="SENSOR_SEQUENCE_RESULT_FROM_FUTURE"):
        validate_runtime_alignment(_observation(1, 0.1), command, result)


def test_json_artifacts_are_relative_content_addressed_and_canonical(
    tmp_path: Path,
) -> None:
    reference = write_json_artifact(
        tmp_path,
        Path("frames/00000001/observation.json"),
        {"z": 1, "a": [2, 3]},
    )

    assert reference.relative_path == "frames/00000001/observation.json"
    assert len(reference.digest) == 64
    assert (tmp_path / reference.relative_path).read_text() == '{"a":[2,3],"z":1}\n'


def _observation(sequence_id: int, time_s: float) -> SimulationObservation:
    return SimulationObservation(
        sequence_id=sequence_id,
        simulation_time_s=time_s,
        chassis_position_m=(0.0, 0.0, 0.5),
        chassis_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        chassis_velocity=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        joint_positions={},
        joint_limits={},
        contacts={},
        water_enabled=False,
        brush_capability_mode=BrushCapabilityMode.VISUAL_ONLY,
    )
