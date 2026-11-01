"""Repeatable fake scene for runtime actuator command lifecycle tests."""

from dataclasses import dataclass, field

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
from robot_cleaner.simulation.infrastructure.fakes.clock import FakeSimulationClock


@dataclass
class FakeSimulatorBackend:
    """Records applied commands and advances only the supplied simulation clock."""

    clock: FakeSimulationClock
    seed: int = 0
    actuator_command_duration_s: float = 0.1
    received_commands: list[DriveVelocityActuatorCommand] = field(default_factory=list)
    received_mast_commands: list[MastPositionActuatorCommand] = field(
        default_factory=list
    )
    received_mast_velocity_commands: list[MastVelocityActuatorCommand] = field(
        default_factory=list
    )
    received_water_commands: list[WaterSetActuatorCommand] = field(default_factory=list)
    water_enabled: bool = False
    motion_halt_count: int = 0
    drive_active: bool = False

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult:
        """Capture an authorized actuator command for drive and return an acknowledgement."""
        self.received_commands.append(actuator_command)
        self.drive_active = (
            actuator_command.linear_velocity_mps != 0.0
            or actuator_command.angular_velocity_radps != 0.0
        )
        completed_at_s = self.clock.advance(self.actuator_command_duration_s)
        return DriveActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=completed_at_s,
            applied_linear_velocity_mps=actuator_command.linear_velocity_mps,
            applied_angular_velocity_radps=actuator_command.angular_velocity_radps,
        )

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult:
        """Capture an authorized actuator command for the mast."""
        self.received_mast_commands.append(actuator_command)
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.advance(self.actuator_command_duration_s),
            actuator_command_type="mast_position",
        )

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult:
        """Capture an authorized persistent actuator command for mast velocity."""
        self.received_mast_velocity_commands.append(actuator_command)
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.advance(self.actuator_command_duration_s),
            actuator_command_type="mast_velocity",
        )

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult:
        """Capture an authorized actuator command for water."""
        self.received_water_commands.append(actuator_command)
        self.water_enabled = actuator_command.enabled
        return ActuatorCommandResult(
            actuator_command_sequence_id=actuator_command.sequence_id,
            completed_at_s=self.clock.advance(self.actuator_command_duration_s),
            actuator_command_type="water_set",
        )

    def halt_motion(self) -> None:
        """Return the repeatable safe outcome used by pause, the freshness bound, and E-stop."""
        self.motion_halt_count += 1
        self.drive_active = False
        self.water_enabled = False
