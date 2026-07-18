"""Environment contract implemented by fake and later Genesis adapters."""

from typing import Protocol

from robot_cleaner.domain.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.domain.results import ActuatorCommandResult, CommandResult


class RuntimeEnvironment(Protocol):
    """Executes only already-authorized semantic commands."""

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Apply a drive command and return its typed result."""
        ...

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        """Apply an authorized mast command."""
        ...

    def execute_mast_velocity(
        self, command: MastVelocityCommand
    ) -> ActuatorCommandResult:
        """Apply an authorized persistent mast velocity or hold command."""
        ...

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        """Apply an authorized water command."""
        ...

    def halt_motion(self) -> None:
        """Put simulated actuators into their deterministic safe stopped condition."""
        ...
