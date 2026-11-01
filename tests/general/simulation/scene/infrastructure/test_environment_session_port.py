"""The factory session is the runtime port, not a second adapter path."""

from __future__ import annotations

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    CommandResult,
)
from robot_cleaner.simulation.models import SimulationFault, SimulationObservation
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    EnvironmentIdentity,
    EnvironmentSession,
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

    def reset(self, seed: int | None = None) -> SimulationObservation:
        del seed
        raise NotImplementedError

    def observe(self) -> SimulationObservation:
        raise NotImplementedError

    def step(self, steps: int = 1) -> SimulationObservation:
        del steps
        raise NotImplementedError

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        del command
        raise NotImplementedError

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        del command
        raise NotImplementedError

    def execute_mast_velocity(
        self, command: MastVelocityCommand
    ) -> ActuatorCommandResult:
        self.velocity_commands.append(command.sequence_id)
        return _result(command.sequence_id, "mast_velocity")

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        del command
        raise NotImplementedError

    def halt_motion(self) -> None:
        self.halted = True

    def close(self) -> None:
        return None


def _result(sequence_id: int, command_type: str) -> ActuatorCommandResult:
    return ActuatorCommandResult(
        command_sequence_id=sequence_id,
        completed_at_s=0.0,
        command_type=command_type,
    )


def test_session_exposes_the_runtime_port_and_clock() -> None:
    adapter = _Adapter()
    session = EnvironmentSession(
        identity=EnvironmentIdentity(
            request_digest="0" * 64,
            environment_configuration_digest="1" * 64,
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
