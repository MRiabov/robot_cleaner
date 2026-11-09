"""Repeatable authority and physical interlocks for bounded actuator commands."""

from dataclasses import dataclass

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    SemanticActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
    MAXIMUM_ANGULAR_RADPS,
    MAXIMUM_LINEAR_MPS,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    RuntimeStateSnapshot,
    SafetyInputs,
)


@dataclass
class RuntimeSafetyGate:
    """Actuator command gate that refuses with a reason, independent of fake or simulator adapters."""

    maximum_actuator_command_age_s: float = 0.5
    maximum_safety_input_age_s: float = 0.5
    # Hardware ADR 17: the tilt is current within 0.1 s, and a tilt beyond the
    # accepted slope refuses mast operation.
    maximum_tilt_age_s: float = 0.1
    maximum_slope_rad: float = 0.12
    minimum_support_load_n: float = 50.0
    last_accepted_sequence_id: int = 0

    def authorize_drive(
        self,
        actuator_command: DriveVelocityActuatorCommand,
        runtime_snapshot: RuntimeStateSnapshot,
        safety: SafetyInputs | None,
        active_authority: ActuatorCommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize drive only in a fresh mobility-safe run state."""
        common = self._authorize_common(
            actuator_command, runtime_snapshot, safety, active_authority
        )
        if common is not None:
            return common
        if runtime_snapshot.physical_mode is not PhysicalMode.MOBILITY:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if not self._workflow_permits_motion(runtime_snapshot):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_INPUTS
        if not safety.mast_head_mobility_safe or not safety.stabilizers_retracted:
            return CommandRejectionReason.DRIVE_PRECONDITION_FAILED
        if (
            abs(actuator_command.linear_velocity_mps) > MAXIMUM_LINEAR_MPS + 1.0e-9
            or abs(actuator_command.angular_velocity_radps)
            > MAXIMUM_ANGULAR_RADPS + 1.0e-9
        ):
            return CommandRejectionReason.ACTUATOR_COMMAND_EXCEEDS_MECHANISM
        return self._accept_sequence(actuator_command)

    def authorize_mast(
        self,
        actuator_command: MastPositionActuatorCommand | MastVelocityActuatorCommand,
        runtime_snapshot: RuntimeStateSnapshot,
        safety: SafetyInputs | None,
        active_authority: ActuatorCommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize mast only with stopped chassis and loaded front supports."""
        common = self._authorize_common(
            actuator_command, runtime_snapshot, safety, active_authority
        )
        if common is not None:
            return common
        if runtime_snapshot.physical_mode is not PhysicalMode.MAST_OPERATION:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if not self._workflow_permits_motion(runtime_snapshot):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_INPUTS
        tilt_rejection = self.tilt_rejection(safety, runtime_snapshot.simulation_time_s)
        if tilt_rejection is not None:
            return tilt_rejection
        if not self.mast_preconditions_met(
            safety, simulation_time_s=runtime_snapshot.simulation_time_s
        ):
            return CommandRejectionReason.MAST_PRECONDITION_FAILED
        if not self._mast_envelope_permits(actuator_command):
            return CommandRejectionReason.ACTUATOR_COMMAND_EXCEEDS_MECHANISM
        return self._accept_sequence(actuator_command)

    def authorize_water(
        self,
        actuator_command: WaterSetActuatorCommand,
        runtime_snapshot: RuntimeStateSnapshot,
        safety: SafetyInputs | None,
        active_authority: ActuatorCommandAuthority,
    ) -> CommandRejectionReason | None:
        """Authorize water only in a current, loaded mast-operation run state."""
        common = self._authorize_common(
            actuator_command, runtime_snapshot, safety, active_authority
        )
        if common is not None:
            return common
        if runtime_snapshot.physical_mode is not PhysicalMode.MAST_OPERATION:
            return CommandRejectionReason.INVALID_PHYSICAL_MODE
        if (
            actuator_command.enabled
            and runtime_snapshot.workflow_state is not WorkflowState.CLEANING
        ):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if not self._workflow_permits_motion(runtime_snapshot):
            return CommandRejectionReason.INVALID_WORKFLOW_STATE
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_INPUTS
        tilt_rejection = self.tilt_rejection(safety, runtime_snapshot.simulation_time_s)
        if tilt_rejection is not None:
            return tilt_rejection
        if not self.mast_preconditions_met(
            safety, simulation_time_s=runtime_snapshot.simulation_time_s
        ):
            return CommandRejectionReason.MAST_PRECONDITION_FAILED
        return self._accept_sequence(actuator_command)

    def _mast_envelope_permits(
        self,
        actuator_command: MastPositionActuatorCommand | MastVelocityActuatorCommand,
    ) -> bool:
        """Reject a structurally valid actuator command outside this envelope."""
        if isinstance(actuator_command, MastPositionActuatorCommand):
            return (
                MAST_YAW_MIN_RAD - 1.0e-9
                <= actuator_command.yaw_rad
                <= MAST_YAW_MAX_RAD + 1.0e-9
                and MAST_ELEVATION_MIN_RAD - 1.0e-9
                <= actuator_command.elevation_rad
                <= MAST_ELEVATION_MAX_RAD + 1.0e-9
                and MAST_EXTENSION_MIN_M - 1.0e-9
                <= actuator_command.extension_m
                <= MAST_EXTENSION_MAX_M + 1.0e-9
            )
        return (
            abs(actuator_command.yaw_velocity_radps) <= MAXIMUM_MAST_YAW_RADPS + 1.0e-9
            and abs(actuator_command.elevation_velocity_radps)
            <= MAXIMUM_MAST_ELEVATION_RADPS + 1.0e-9
            and abs(actuator_command.extension_velocity_mps)
            <= MAXIMUM_MAST_EXTENSION_MPS + 1.0e-9
        )

    def mast_preconditions_met(
        self, safety: SafetyInputs, *, simulation_time_s: float
    ) -> bool:
        """Check the stationary, hold, support, load, and measured-tilt inputs."""
        return (
            safety.chassis_stationary
            and safety.drive_hold_engaged
            and safety.front_stabilizers_deployed
            and safety.left_support_load_n >= self.minimum_support_load_n
            and safety.right_support_load_n >= self.minimum_support_load_n
            and self.tilt_rejection(safety, simulation_time_s) is None
        )

    def tilt_rejection(
        self, safety: SafetyInputs, simulation_time_s: float
    ) -> CommandRejectionReason | None:
        """Return why the measured tilt cannot support mast operation, if it cannot."""
        if safety.tilt_observed_at_s is None:
            return CommandRejectionReason.MISSING_TILT
        age_s = simulation_time_s - safety.tilt_observed_at_s
        if age_s < 0.0 or age_s > self.maximum_tilt_age_s:
            return CommandRejectionReason.STALE_TILT
        if (
            max(abs(safety.tilt_roll_rad), abs(safety.tilt_pitch_rad))
            > self.maximum_slope_rad
        ):
            return CommandRejectionReason.UNSAFE_TILT
        return None

    def mobility_preconditions_met(self, safety: SafetyInputs) -> bool:
        """Check the mast/head park and retracted-stabilizer interlock."""
        return safety.mast_head_mobility_safe and safety.stabilizers_retracted

    def _authorize_common(
        self,
        actuator_command: SemanticActuatorCommand,
        runtime_snapshot: RuntimeStateSnapshot,
        safety: SafetyInputs | None,
        active_authority: ActuatorCommandAuthority,
    ) -> CommandRejectionReason | None:
        if runtime_snapshot.e_stop_active:
            return CommandRejectionReason.E_STOP_ACTIVE
        if actuator_command.authority is not active_authority:
            return CommandRejectionReason.UNAUTHORIZED_ACTOR
        actuator_command_age_s = (
            runtime_snapshot.simulation_time_s - actuator_command.issued_at_s
        )
        if (
            actuator_command_age_s < 0.0
            or actuator_command_age_s > self.maximum_actuator_command_age_s
        ):
            return CommandRejectionReason.STALE_ACTUATOR_COMMAND
        if safety is None:
            return CommandRejectionReason.MISSING_SAFETY_INPUTS
        safety_input_age_s = runtime_snapshot.simulation_time_s - safety.observed_at_s
        if (
            safety_input_age_s < 0.0
            or safety_input_age_s > self.maximum_safety_input_age_s
        ):
            return CommandRejectionReason.STALE_SAFETY_INPUTS
        if actuator_command.sequence_id <= self.last_accepted_sequence_id:
            return CommandRejectionReason.SEQUENCE_OUT_OF_ORDER
        return None

    def _workflow_permits_motion(self, runtime_snapshot: RuntimeStateSnapshot) -> bool:
        return runtime_snapshot.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }

    def _accept_sequence(self, actuator_command: SemanticActuatorCommand) -> None:
        self.last_accepted_sequence_id = actuator_command.sequence_id
        return None
