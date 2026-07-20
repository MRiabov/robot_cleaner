"""Deterministic fake environment for runtime command lifecycle tests."""

from dataclasses import dataclass, field

from robot_cleaner.contracts.control.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    WaterSetCommand,
)
from robot_cleaner.contracts.control.results import ActuatorCommandResult, CommandResult
from robot_cleaner.contracts.jobs.cleaning import MastTargetPose
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock


@dataclass
class FakeEnvironment:
    """Records applied commands and advances only the supplied simulation clock."""

    clock: FakeSimulationClock
    seed: int = 0
    command_duration_s: float = 0.1
    received_commands: list[DriveVelocityCommand] = field(default_factory=list)
    received_mast_commands: list[MastPositionCommand] = field(default_factory=list)
    received_mast_velocity_commands: list[MastVelocityCommand] = field(
        default_factory=list
    )
    received_water_commands: list[WaterSetCommand] = field(default_factory=list)
    water_enabled: bool = False
    motion_halt_count: int = 0
    drive_active: bool = False

    def execute_drive(self, command: DriveVelocityCommand) -> CommandResult:
        """Record an authorized drive command and return an acknowledgement."""
        self.received_commands.append(command)
        self.drive_active = (
            command.linear_velocity_mps != 0.0 or command.angular_velocity_radps != 0.0
        )
        completed_at_s = self.clock.advance(self.command_duration_s)
        return CommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=completed_at_s,
            applied_linear_velocity_mps=command.linear_velocity_mps,
            applied_angular_velocity_radps=command.angular_velocity_radps,
        )

    def execute_mast(self, command: MastPositionCommand) -> ActuatorCommandResult:
        """Record an authorized mast command."""
        self.received_mast_commands.append(command)
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.advance(self.command_duration_s),
            command_type="mast_position",
            measured_mast_pose=MastTargetPose(
                yaw_rad=command.yaw_rad,
                elevation_rad=command.elevation_rad,
                extension_m=command.extension_m,
            ),
        )

    def execute_mast_velocity(
        self, command: MastVelocityCommand
    ) -> ActuatorCommandResult:
        """Record an authorized persistent mast velocity command."""
        self.received_mast_velocity_commands.append(command)
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.advance(
                command.hold_duration_s or self.command_duration_s
            ),
            command_type="mast_velocity",
        )

    def execute_water(self, command: WaterSetCommand) -> ActuatorCommandResult:
        """Record an authorized water command."""
        self.received_water_commands.append(command)
        self.water_enabled = command.enabled
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=self.clock.advance(self.command_duration_s),
            command_type="water_set",
        )

    def halt_motion(self) -> None:
        """Record the deterministic safe outcome used by pause, watchdog, and E-stop."""
        self.motion_halt_count += 1
        self.drive_active = False
        self.water_enabled = False
