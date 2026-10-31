"""Deterministic authority and physical interlocks for bounded commands."""

from dataclasses import dataclass

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    CommandAuthority,
    DriveVelocityCommand,
    MastPositionCommand,
    MastVelocityCommand,
    SemanticCommand,
    WaterSetCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    RuntimeObservation,
    SafetyInputs,
)


@dataclass
class RuntimeSafetyGate:
    """Fail-closed command gate independent of fake or Genesis adapters."""

    maximum_command_age_s: float = 0.5
    maximum_observation_age_s: float = 0.5
    minimum_support_load_n: float = 50.0
    last_accepted_sequence_id: int = 0

    def authorize_drive(
        self,
        command: DriveVelocityCommand,
        observation: RuntimeObservation,
        safety: SafetyInputs | None,
        active_authority: CommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize drive only in a fresh, mobility-safe state."""
        common = self._authorize_common(command, observation, safety, active_authority)
        if common is not None:
            return common
        if observation.physical_mode is not PhysicalMode.MOBILITY:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if not self._workflow_permits_motion(observation):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_OBSERVATION
        if not safety.mast_head_mobility_safe or not safety.stabilizers_retracted:
            return CommandRejectionReason.DRIVE_PRECONDITION_FAILED
        return self._accept_sequence(command)

    def authorize_mast(
        self,
        command: MastPositionCommand | MastVelocityCommand,
        observation: RuntimeObservation,
        safety: SafetyInputs | None,
        active_authority: CommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize mast only with stopped chassis and loaded front supports."""
        common = self._authorize_common(command, observation, safety, active_authority)
        if common is not None:
            return common
        if observation.physical_mode is not PhysicalMode.MAST_OPERATION:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if not self._workflow_permits_motion(observation):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_OBSERVATION
        if not self.mast_preconditions_met(safety):
            return CommandRejectionReason.MAST_PRECONDITION_FAILED
        return self._accept_sequence(command)

    def authorize_water(
        self,
        command: WaterSetCommand,
        observation: RuntimeObservation,
        safety: SafetyInputs | None,
        active_authority: CommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize water only in a current, loaded mast-operation state."""
        common = self._authorize_common(command, observation, safety, active_authority)
        if common is not None:
            return common
        if observation.physical_mode is not PhysicalMode.MAST_OPERATION:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if command.enabled and observation.workflow_state is not WorkflowState.CLEANING:
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if not self._workflow_permits_motion(observation):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_OBSERVATION
        if not self.mast_preconditions_met(safety):
            return CommandRejectionReason.MAST_PRECONDITION_FAILED
        return self._accept_sequence(command)

    def mast_preconditions_met(self, safety: SafetyInputs) -> bool:
        """Check the mandatory stationary, drive-hold, support, and load inputs."""
        return (
            safety.chassis_stationary
            and safety.drive_hold_engaged
            and safety.front_stabilizers_deployed
            and safety.left_support_load_n >= self.minimum_support_load_n
            and safety.right_support_load_n >= self.minimum_support_load_n
        )

    def mobility_preconditions_met(self, safety: SafetyInputs) -> bool:
        """Check the mast/head park and retracted-stabilizer interlock."""
        return safety.mast_head_mobility_safe and safety.stabilizers_retracted

    def _authorize_common(
        self,
        command: SemanticCommand,
        observation: RuntimeObservation,
        safety: SafetyInputs | None,
        active_authority: CommandAuthority,
    ) -> CommandRejectionReason | None:
        if observation.e_stop_active:
            return CommandRejectionReason.E_STOP_ACTIVE
        if command.authority is not active_authority:
            return CommandRejectionReason.UNAUTHORIZED_ACTOR
        command_age_s = observation.simulation_time_s - command.issued_at_s
        if command_age_s < 0.0 or command_age_s > self.maximum_command_age_s:
            return CommandRejectionReason.STALE_COMMAND
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_OBSERVATION
        observation_age_s = observation.simulation_time_s - safety.observed_at_s
        if (
            observation_age_s < 0.0
            or observation_age_s > self.maximum_observation_age_s
        ):
            return CommandRejectionReason.STALE_OBSERVATION
        if command.sequence_id <= self.last_accepted_sequence_id:
            return CommandRejectionReason.SEQUENCE_OUT_OF_ORDER
        return None

    def _workflow_permits_motion(self, observation: RuntimeObservation) -> bool:
        return observation.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }

    def _accept_sequence(self, command: SemanticCommand) -> None:
        self.last_accepted_sequence_id = command.sequence_id
        return None
