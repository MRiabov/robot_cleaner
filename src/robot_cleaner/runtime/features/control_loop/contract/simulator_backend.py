"""Authorized actuator execution port required by the robot runtime."""

from typing import Protocol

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


class RuntimeSimulatorBackend(Protocol):
    """Execute only already-authorized semantic commands."""

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        """Apply a drive actuator command and return its typed result."""
        ...

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        """Apply an authorized mast actuator command."""
        ...

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        """Apply an authorized persistent mast velocity or hold actuator command."""
        ...

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        """Apply an authorized water actuator command."""
        ...

    def halt_motion(self) -> None:
        """Put actuators into the same safe stopped condition on every call."""
        ...
