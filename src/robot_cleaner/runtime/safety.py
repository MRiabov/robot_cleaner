"""Deterministic authorization for the initial bounded drive command."""

from dataclasses import dataclass

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.faults import CommandRejectionReason
from robot_cleaner.domain.observations import RuntimeObservation
from robot_cleaner.domain.state import PhysicalMode, WorkflowState


@dataclass
class DriveSafetyGate:
    """Fail-closed drive authorization with freshness and sequence semantics."""

    maximum_command_age_s: float = 0.5
    last_accepted_sequence_id: int = 0

    def authorize(
        self, command: DriveVelocityCommand, observation: RuntimeObservation
    ) -> CommandRejectionReason | None:
        """Return a stable rejection reason, or ``None`` when execution is allowed."""
        if observation.e_stop_active:
            return CommandRejectionReason.E_STOP_ACTIVE
        if observation.physical_mode is not PhysicalMode.MOBILITY:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if observation.workflow_state is not WorkflowState.MANUAL:
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        command_age_s = observation.simulation_time_s - command.issued_at_s
        if command_age_s < 0.0 or command_age_s > self.maximum_command_age_s:
            return CommandRejectionReason.STALE_COMMAND
        if command.sequence_id <= self.last_accepted_sequence_id:
            return CommandRejectionReason.SEQUENCE_OUT_OF_ORDER
        self.last_accepted_sequence_id = command.sequence_id
        return None
