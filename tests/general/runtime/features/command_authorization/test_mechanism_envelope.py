"""A structurally valid command outside the mechanism is refused at the gate."""

from __future__ import annotations

from robot_cleaner.runtime.features.command_authorization.authorization import (
    RuntimeSafetyGate,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    RuntimeStateSnapshot,
    SafetyInputs,
)


def _observation(mode: PhysicalMode) -> RuntimeStateSnapshot:
    return RuntimeStateSnapshot(
        sequence_id=0,
        simulation_time_s=1.0,
        workflow_state=WorkflowState.READY_TO_CLEAN,
        physical_mode=mode,
        e_stop_active=False,
    )


def test_drive_above_the_mechanism_limit_is_rejected() -> None:
    gate = RuntimeSafetyGate()
    result = gate.authorize_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=1.0,
            linear_velocity_mps=0.21,
            angular_velocity_radps=0.0,
        ),
        _observation(PhysicalMode.MOBILITY),
        SafetyInputs(
            observed_at_s=1.0,
            mast_head_mobility_safe=True,
            stabilizers_retracted=True,
        ),
        ActuatorCommandAuthority.LOCAL,
    )
    assert result is CommandRejectionReason.ACTUATOR_COMMAND_EXCEEDS_MECHANISM


def test_mast_elevation_above_the_mechanism_limit_is_rejected() -> None:
    gate = RuntimeSafetyGate()
    result = gate.authorize_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=1.0,
            yaw_rad=0.0,
            elevation_rad=1.2,
            extension_m=1.0,
        ),
        _observation(PhysicalMode.MAST_OPERATION),
        SafetyInputs(
            observed_at_s=1.0,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=60.0,
            right_support_load_n=60.0,
            tilt_roll_rad=0.0,
            tilt_pitch_rad=0.0,
            tilt_observed_at_s=1.0,
        ),
        ActuatorCommandAuthority.LOCAL,
    )
    assert result is CommandRejectionReason.ACTUATOR_COMMAND_EXCEEDS_MECHANISM
