"""Runtime authority, safety interlocks, and simulator-neutral actuator command dispatch."""

from dataclasses import dataclass, field

from robot_cleaner.runtime.features.command_authorization.authorization import (
    RuntimeSafetyGate,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
    WaterSetActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
    RuntimeFault,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
    DriveActuatorCommandResult,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)
from robot_cleaner.runtime.features.command_authorization.transitions import (
    is_valid_physical_mode_transition,
    is_valid_workflow_transition,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.runtime.features.control_loop.contract.simulator_backend import (
    RuntimeSimulatorBackend,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    RuntimeStateSnapshot,
    SafetyInputs,
)
from robot_cleaner.runtime.models import EventLog, EventName


@dataclass
class RuntimeController:
    """The single authorization point between policy proposals and an adapter."""

    simulator_backend: RuntimeSimulatorBackend
    clock: SimulationClock
    event_log: EventLog = field(default_factory=EventLog)
    safety_gate: RuntimeSafetyGate = field(default_factory=RuntimeSafetyGate)
    workflow_state: WorkflowState = WorkflowState.BOOTING
    physical_mode: PhysicalMode = PhysicalMode.TRANSPORT
    safety_inputs: SafetyInputs | None = None
    active_authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL
    remote_control_enabled: bool = False
    e_stop_active: bool = False
    runtime_state_snapshot_sequence_id: int = 0
    last_motion_keepalive_s: float | None = None
    motion_active: bool = False
    water_active: bool = False

    def runtime_state_snapshot(self) -> RuntimeStateSnapshot:
        """Return the current authoritative runtime snapshot."""
        return RuntimeStateSnapshot(
            sequence_id=self.runtime_state_snapshot_sequence_id,
            simulation_time_s=self.clock.now_s,
            workflow_state=self.workflow_state,
            physical_mode=self.physical_mode,
            e_stop_active=self.e_stop_active,
        )

    def update_safety_inputs(self, inputs: SafetyInputs) -> None:
        """Install fresh safety telemetry supplied by an adapter, replacing the previous inputs."""
        self.safety_inputs = inputs
        self._mark_runtime_state_snapshot_changed()

    def transition_workflow(self, target: WorkflowState) -> None:
        """Perform an explicit workflow transition or reject an invalid request."""
        if not is_valid_workflow_transition(self.workflow_state, target):
            self._emit(
                EventName.WORKFLOW_STATE_TRANSITION_REJECTED,
                {
                    "from_workflow_state": self.workflow_state,
                    "to_workflow_state": target,
                    "reason": "INVALID_TRANSITION",
                },
            )
            msg = f"invalid workflow transition: {self.workflow_state} -> {target}"
            raise ValueError(msg)
        previous = self.workflow_state
        self.workflow_state = target
        self.e_stop_active = target is WorkflowState.E_STOP
        self._mark_runtime_state_snapshot_changed()
        self._emit(
            EventName.WORKFLOW_STATE_TRANSITION,
            {"from_workflow_state": previous, "to_workflow_state": target},
        )

    def transition_physical_mode(self, target: PhysicalMode) -> None:
        """Transition modes only when the relevant independent interlock is current."""
        if not is_valid_physical_mode_transition(self.physical_mode, target):
            self._emit(
                EventName.PHYSICAL_MODE_TRANSITION_REJECTED,
                {
                    "from_mode": self.physical_mode,
                    "to_mode": target,
                    "reason": "INVALID_TRANSITION",
                },
            )
            msg = f"invalid physical-mode transition: {self.physical_mode} -> {target}"
            raise ValueError(msg)
        if (
            target is PhysicalMode.MOBILITY
            and not self.safety_gate.mobility_preconditions_met(
                self._current_safety_inputs()
            )
        ):
            reason = "MOBILITY_PRECONDITIONS_NOT_MET"
            self._emit(
                EventName.PHYSICAL_MODE_TRANSITION_REJECTED,
                {
                    "from_mode": self.physical_mode,
                    "to_mode": target,
                    "reason": reason,
                },
            )
            msg = "mobility requires the mast/head safe pose and retracted stabilizers"
            raise ValueError(msg)
        if (
            target is PhysicalMode.MAST_OPERATION
            and not self.safety_gate.mast_preconditions_met(
                self._current_safety_inputs(),
                simulation_time_s=self.clock.now_s,
            )
        ):
            reason = "MAST_PRECONDITIONS_NOT_MET"
            self._emit(
                EventName.PHYSICAL_MODE_TRANSITION_REJECTED,
                {
                    "from_mode": self.physical_mode,
                    "to_mode": target,
                    "reason": reason,
                },
            )
            msg = "mast operation requires stationary, held, loaded stabilizers"
            raise ValueError(msg)
        previous = self.physical_mode
        if target is not PhysicalMode.MOBILITY:
            self._halt_motion()
        self.physical_mode = target
        self._mark_runtime_state_snapshot_changed()
        self._emit(
            EventName.PHYSICAL_MODE_TRANSITION,
            {"from_mode": previous, "to_mode": target},
        )

    def boot_complete(self) -> None:
        self.transition_workflow(WorkflowState.DISABLED)

    def enable_manual(self) -> None:
        self.transition_workflow(WorkflowState.MANUAL)

    def enter_mobility(self) -> None:
        self.transition_physical_mode(PhysicalMode.MOBILITY)

    def persist_run_seed(self, seed: int) -> None:
        if seed < 0:
            raise ValueError("simulation seed must be non-negative")
        self._emit(EventName.RUN_STARTED, {"seed": seed})

    def select_control_source(self, authority: ActuatorCommandAuthority) -> None:
        """Select the current P0 control source through the local control interface."""
        if (
            authority is ActuatorCommandAuthority.REMOTE
            and not self.remote_control_enabled
        ):
            raise ValueError("remote control is not enabled")
        if authority is not self.active_authority:
            self._halt_motion()
        self.active_authority = authority
        self._emit(
            EventName.CONTROL_SOURCE_INTERVENTION,
            {"action": "select_control_source", "authority": authority},
        )

    def enable_remote_control(self) -> None:
        """Allow REMOTE to be selected as a control source."""
        self.remote_control_enabled = True
        self._emit(
            EventName.CONTROL_SOURCE_INTERVENTION,
            {"action": "enable_remote", "authority": ActuatorCommandAuthority.LOCAL},
        )

    def disable_remote_control(self) -> None:
        """Apply local remote lockout and restore local control precedence."""
        if self.active_authority is ActuatorCommandAuthority.REMOTE:
            self._halt_motion()
        self.remote_control_enabled = False
        self.active_authority = ActuatorCommandAuthority.LOCAL
        self._emit(
            EventName.CONTROL_SOURCE_INTERVENTION,
            {"action": "disable_remote", "authority": ActuatorCommandAuthority.LOCAL},
        )

    def pause(
        self, authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL
    ) -> None:
        """Stop motion and require an explicit later resume transition."""
        self._require_authority(authority)
        if self.workflow_state not in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }:
            raise ValueError("pause is not valid in the current workflow state")
        self._halt_motion()
        self.transition_workflow(WorkflowState.PAUSED)
        self._emit(
            EventName.CONTROL_SOURCE_INTERVENTION,
            {"action": "pause", "authority": authority},
        )

    def resume(
        self,
        target: WorkflowState,
        authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL,
    ) -> None:
        """Resume only through an explicit authorized PAUSED transition."""
        self._require_authority(authority)
        if self.workflow_state is not WorkflowState.PAUSED:
            raise ValueError("resume requires the PAUSED workflow state")
        self.transition_workflow(target)
        self._emit(
            EventName.CONTROL_SOURCE_INTERVENTION,
            {"action": "resume", "authority": authority},
        )

    def abort(
        self, authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL
    ) -> None:
        """Stop all motion and return the workflow to manual recovery."""
        self._require_authority(authority)
        if self.workflow_state is not WorkflowState.PAUSED:
            self.pause(authority)
        self.transition_workflow(WorkflowState.MANUAL)
        self._emit(EventName.ABORT, {"authority": authority})

    def activate_e_stop(self) -> None:
        """Preempt any workflow state and disable all actuator paths."""
        self._halt_motion()
        if self.workflow_state is not WorkflowState.E_STOP:
            self.transition_workflow(WorkflowState.E_STOP)
        self._emit(EventName.E_STOP, {"active": True})

    def reset_e_stop(self) -> None:
        """Require explicit reset before leaving E-stop."""
        if self.workflow_state is not WorkflowState.E_STOP:
            raise ValueError("E-stop is not active")
        self.transition_workflow(WorkflowState.DISABLED)
        if self.physical_mode is PhysicalMode.FAULT_LOCKOUT:
            self.transition_physical_mode(PhysicalMode.TRANSPORT)

    def raise_fault(self, fault: RuntimeFault) -> None:
        self._halt_motion()
        if self.workflow_state not in {WorkflowState.FAULT, WorkflowState.E_STOP}:
            self.transition_workflow(WorkflowState.FAULT)
        if self.physical_mode is not PhysicalMode.FAULT_LOCKOUT:
            previous = self.physical_mode
            self.physical_mode = PhysicalMode.FAULT_LOCKOUT
            self._mark_runtime_state_snapshot_changed()
            self._emit(
                EventName.PHYSICAL_MODE_TRANSITION,
                {"from_mode": previous, "to_mode": PhysicalMode.FAULT_LOCKOUT},
            )
        self._emit(
            EventName.FAULT,
            {"fault_code": fault.code, "occurred_at_s": fault.occurred_at_s},
        )

    def reset_fault(self) -> None:
        if self.workflow_state is not WorkflowState.FAULT:
            raise ValueError("fault reset requires the FAULT workflow state")
        self.transition_workflow(WorkflowState.DISABLED)
        self.transition_physical_mode(PhysicalMode.TRANSPORT)

    def check_freshness_bound(self) -> bool:
        """Pause motion when an active mode loses its required keepalive."""
        if (
            not self.motion_active
            or self.last_motion_keepalive_s is None
            or self.physical_mode
            not in {PhysicalMode.MOBILITY, PhysicalMode.MAST_OPERATION}
        ):
            return False
        if (
            self.clock.now_s - self.last_motion_keepalive_s
            <= self.safety_gate.maximum_actuator_command_age_s
        ):
            return False
        self._halt_motion()
        if self.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }:
            self.transition_workflow(WorkflowState.PAUSED)
        self._emit(
            EventName.FRESHNESS_BOUND_TIMEOUT,
            {"timeout_s": self.safety_gate.maximum_actuator_command_age_s},
        )
        return True

    def check_safety_freshness(self) -> bool:
        """Stop active motion when the latest safety telemetry is not current."""
        if (
            not self.motion_active
            and not self.water_active
            or self._safety_inputs_are_current()
        ):
            return False
        self._halt_and_pause_for_safety_input_loss()
        return True

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> DriveActuatorCommandResult | CommandRejectionReason:
        self._apply_local_precedence(actuator_command.authority)
        rejection = self.safety_gate.authorize_drive(
            actuator_command,
            self.runtime_state_snapshot(),
            self.safety_inputs,
            self.active_authority,
        )
        if rejection is not None:
            return self._reject_with_safe_outcome(
                actuator_command.sequence_id, rejection
            )
        self._accept(actuator_command.sequence_id, "drive")
        result = self.simulator_backend.execute_drive(actuator_command)
        self.motion_active = (
            result.status is ActuatorCommandResultStatus.SUCCEEDED
            and (
                actuator_command.linear_velocity_mps != 0.0
                or actuator_command.angular_velocity_radps != 0.0
            )
        )
        self.last_motion_keepalive_s = self.clock.now_s if self.motion_active else None
        self._reconcile_adapter_result(result, "drive")
        return result

    def execute_mast(
        self, actuator_command: MastPositionActuatorCommand
    ) -> ActuatorCommandResult | CommandRejectionReason:
        self._apply_local_precedence(actuator_command.authority)
        rejection = self.safety_gate.authorize_mast(
            actuator_command,
            self.runtime_state_snapshot(),
            self.safety_inputs,
            self.active_authority,
        )
        if rejection is not None:
            return self._reject_with_safe_outcome(
                actuator_command.sequence_id, rejection
            )
        self._accept(actuator_command.sequence_id, "mast")
        result = self.simulator_backend.execute_mast(actuator_command)
        self.motion_active = False
        self.last_motion_keepalive_s = None
        self._reconcile_adapter_result(result, result.actuator_command_type)
        return result

    def execute_mast_velocity(
        self, actuator_command: MastVelocityActuatorCommand
    ) -> ActuatorCommandResult | CommandRejectionReason:
        """Authorize and install a persistent manual mast velocity target."""
        self._apply_local_precedence(actuator_command.authority)
        rejection = self.safety_gate.authorize_mast(
            actuator_command,
            self.runtime_state_snapshot(),
            self.safety_inputs,
            self.active_authority,
        )
        if rejection is not None:
            return self._reject_with_safe_outcome(
                actuator_command.sequence_id, rejection
            )
        self._accept(actuator_command.sequence_id, "mast_velocity")
        result = self.simulator_backend.execute_mast_velocity(actuator_command)
        self.motion_active = (
            result.status is ActuatorCommandResultStatus.SUCCEEDED
            and any(
                velocity != 0.0
                for velocity in (
                    actuator_command.yaw_velocity_radps,
                    actuator_command.elevation_velocity_radps,
                    actuator_command.extension_velocity_mps,
                )
            )
        )
        self.last_motion_keepalive_s = self.clock.now_s if self.motion_active else None
        self._reconcile_adapter_result(result, result.actuator_command_type)
        return result

    def execute_water(
        self, actuator_command: WaterSetActuatorCommand
    ) -> ActuatorCommandResult | CommandRejectionReason:
        self._apply_local_precedence(actuator_command.authority)
        rejection = self.safety_gate.authorize_water(
            actuator_command,
            self.runtime_state_snapshot(),
            self.safety_inputs,
            self.active_authority,
        )
        if rejection is not None:
            return self._reject_with_safe_outcome(
                actuator_command.sequence_id, rejection
            )
        self._accept(actuator_command.sequence_id, "water")
        result = self.simulator_backend.execute_water(actuator_command)
        self.water_active = (
            result.status is ActuatorCommandResultStatus.SUCCEEDED
            and actuator_command.enabled
        )
        self._reconcile_adapter_result(result, result.actuator_command_type)
        return result

    def _require_authority(self, authority: ActuatorCommandAuthority) -> None:
        if (
            authority is not ActuatorCommandAuthority.LOCAL
            and authority is not self.active_authority
        ):
            raise ValueError("actor does not hold control authority")
        if authority is ActuatorCommandAuthority.LOCAL:
            self.active_authority = ActuatorCommandAuthority.LOCAL

    def _accept(self, sequence_id: int, actuator_command_type: str) -> None:
        self._emit(
            EventName.ACTUATOR_COMMAND_ACCEPTED,
            {
                "actuator_command_sequence_id": sequence_id,
                "actuator_command_type": actuator_command_type,
            },
        )

    def _result(
        self,
        sequence_id: int,
        completed_at_s: float,
        actuator_command_type: str,
        status: ActuatorCommandResultStatus,
        failure_reason: str | None,
    ) -> None:
        fields: dict[str, str | int | float | bool] = {
            "actuator_command_sequence_id": sequence_id,
            "completed_at_s": completed_at_s,
            "actuator_command_type": actuator_command_type,
            "status": status,
        }
        if failure_reason is not None:
            fields["failure_reason"] = failure_reason
        self._emit(
            EventName.ACTUATOR_COMMAND_RESULT,
            fields,
        )

    def _reconcile_adapter_result(
        self,
        result: DriveActuatorCommandResult | ActuatorCommandResult,
        actuator_command_type: str,
    ) -> None:
        """Audit every adapter outcome and fail safe after execution rejection."""
        self._result(
            result.actuator_command_sequence_id,
            result.completed_at_s,
            actuator_command_type,
            result.status,
            result.failure_reason,
        )
        if result.status is ActuatorCommandResultStatus.SUCCEEDED:
            return
        self._halt_motion()
        if self.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }:
            self.transition_workflow(WorkflowState.PAUSED)

    def _reject(
        self, sequence_id: int, reason: CommandRejectionReason
    ) -> CommandRejectionReason:
        self._emit(
            EventName.ACTUATOR_COMMAND_REJECTED,
            {"actuator_command_sequence_id": sequence_id, "reason": reason},
        )
        return reason

    def _reject_with_safe_outcome(
        self, sequence_id: int, reason: CommandRejectionReason
    ) -> CommandRejectionReason:
        if reason in {
            CommandRejectionReason.MISSING_SAFETY_INPUTS,
            CommandRejectionReason.STALE_SAFETY_INPUTS,
        } and (self.motion_active or self.water_active):
            self._halt_and_pause_for_safety_input_loss()
        return self._reject(sequence_id, reason)

    def _apply_local_precedence(self, authority: ActuatorCommandAuthority) -> None:
        if (
            authority is ActuatorCommandAuthority.LOCAL
            and self.active_authority is not authority
        ):
            self._halt_motion()
            self.active_authority = ActuatorCommandAuthority.LOCAL
            self._emit(
                EventName.CONTROL_SOURCE_INTERVENTION,
                {"action": "local_override", "authority": authority},
            )

    def _current_safety_inputs(self) -> SafetyInputs:
        if self.safety_inputs is None:
            raise ValueError("current safety inputs are required")
        if not self._safety_inputs_are_current():
            raise ValueError("current safety inputs are stale or future-dated")
        return self.safety_inputs

    def _safety_inputs_are_current(self) -> bool:
        if self.safety_inputs is None:
            return False
        age_s = self.clock.now_s - self.safety_inputs.observed_at_s
        return 0.0 <= age_s <= self.safety_gate.maximum_safety_input_age_s

    def _halt_and_pause_for_safety_input_loss(self) -> None:
        self._halt_motion()
        if self.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }:
            self.transition_workflow(WorkflowState.PAUSED)
        self._emit(EventName.SAFETY_INPUT_LOSS, {"outcome": "halt_and_pause"})

    def _halt_motion(self) -> None:
        self.simulator_backend.halt_motion()
        self.motion_active = False
        self.water_active = False
        self.last_motion_keepalive_s = None

    def _emit(
        self, event_name: EventName, fields: dict[str, str | int | float | bool]
    ) -> None:
        self.event_log.emit(event_name, self.clock.now_s, fields)

    def _mark_runtime_state_snapshot_changed(self) -> None:
        self.runtime_state_snapshot_sequence_id += 1
