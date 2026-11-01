"""The factory session is the runtime port, not a second adapter path."""

from __future__ import annotations

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    DriveActuatorCommandResult,
)
from robot_cleaner.simulation.models import (
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneIdentity,
    SceneSession,
)


class _Clock:
    now_s = 0.0


class _Adapter:
    def __init__(self) -> None:
        self.clock = _Clock()
        self.halted = False
        self.velocity_commands: list[int] = []

    @property
    def faults(self) -> tuple[SimulationFault, ...]:
        return ()

    def reset(self, seed: int | None = None) -> SimulationRuntimeStateSnapshot:
        del seed
        raise NotImplementedError

    def observe(self) -> SimulationRuntimeStateSnapshot:
        raise NotImplementedError

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot:
        del steps
        raise NotImplementedError

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        del actuator_command
        raise NotImplementedError

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        del actuator_command
        raise NotImplementedError

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        self.velocity_commands.append(actuator_command.sequence_id)
        return _result(actuator_command.sequence_id, "mast_velocity")

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        del actuator_command
        raise NotImplementedError

    def halt_motion(self) -> None:
        self.halted = True

    def close(self) -> None:
        return None


def _result(sequence_id: int, actuator_command_type: str) -> ActuatorCommandResult:
    return ActuatorCommandResult(
        actuator_command_sequence_id=sequence_id,
        completed_at_s=0.0,
        actuator_command_type=actuator_command_type,
    )


def test_session_exposes_the_runtime_port_and_clock() -> None:
    adapter = _Adapter()
    session = SceneSession(
        identity=SceneIdentity(
            request_digest="0" * 64,
            scene_configuration_digest="1" * 64,
        ),
        simulation_seed=1,
        adapter=adapter,
    )
    controller = RuntimeController(
        simulator_backend=session,
        clock=session.clock,
    )
    assert controller.clock.now_s == 0.0
    session.halt_motion()
    assert adapter.halted
