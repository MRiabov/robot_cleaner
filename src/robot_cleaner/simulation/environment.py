"""Environment contract implemented by fake and later Genesis adapters."""

from typing import Protocol

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.results import CommandResult


class RuntimeEnvironment(Protocol):
    """Executes only already-authorized semantic commands."""

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Apply a drive command and return its typed result."""
        ...
