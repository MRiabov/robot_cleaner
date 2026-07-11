"""Deterministic fake environment for runtime command lifecycle tests."""

from dataclasses import dataclass, field

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.results import CommandResult
from robot_cleaner.simulation.clock import FakeSimulationClock


@dataclass
class FakeEnvironment:
    """Records applied commands and advances only the supplied simulation clock."""

    clock: FakeSimulationClock
    seed: int = 0
    command_duration_s: float = 0.1
    received_commands: list[DriveVelocityCommand] = field(default_factory=list)

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Record an authorized drive command and return an acknowledgement."""
        self.received_commands.append(command)
        completed_at_s = self.clock.advance(self.command_duration_s)
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=completed_at_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )
