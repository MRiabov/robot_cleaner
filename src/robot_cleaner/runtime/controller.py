"""Runtime orchestration for state transitions and bounded drive execution."""

from dataclasses import dataclass, field

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.events import EventName
from robot_cleaner.domain.faults import CommandRejectionReason, RuntimeFault
from robot_cleaner.domain.observations import RuntimeObservation
from robot_cleaner.domain.results import CommandResult
from robot_cleaner.domain.state import PhysicalMode, WorkflowState
from robot_cleaner.runtime.safety import DriveSafetyGate
from robot_cleaner.runtime.state_machine import (
    is_valid_physical_mode_transition,
    is_valid_workflow_transition,
)
from robot_cleaner.simulation.clock import SimulationClock
from robot_cleaner.simulation.environment import RuntimeEnvironment
from robot_cleaner.telemetry.logger import EventLog


@dataclass
class RuntimeController:
    """Own state and safety authority while delegating execution to an adapter."""

    environment: RuntimeEnvironment
    clock: SimulationClock
    event_log: EventLog = field(default_factory=EventLog)
    safety_gate: DriveSafetyGate = field(default_factory=DriveSafetyGate)
    workflow_state: WorkflowState = WorkflowState.BOOTING
    physical_mode: PhysicalMode = PhysicalMode.TRANSPORT
    e_stop_active: bool = False
    observation_sequence_id: int = 0

    def observation(self) -> RuntimeObservation:
        """Return the current authoritative runtime snapshot."""
        return RuntimeObservation(
            sequence_id=self.observation_sequence_id,
            simulation_time_s=self.clock.now_s,
            workflow_state=self.workflow_state,
            physical_mode=self.physical_mode,
            e_stop_active=self.e_stop_active,
        )

    def transition_workflow(self, target: WorkflowState) -> None:
        """Perform an explicit workflow transition or reject the invalid request."""
        if not is_valid_workflow_transition(self.workflow_state, target):
            self._emit(
                EventName.STATE_TRANSITION_REJECTED,
                {
                    "from_state": self.workflow_state,
                    "to_state": target,
                    "reason": "INVALID_TRANSITION",
                },
            )
            msg = f"invalid workflow transition: {self.workflow_state} -> {target}"
            raise ValueError(msg)
        previous = self.workflow_state
        self.workflow_state = target
        self.e_stop_active = target is WorkflowState.E_STOP
        self._mark_observation_changed()
        self._emit(
            EventName.STATE_TRANSITION,
            {"from_state": previous, "to_state": target},
        )

    def transition_physical_mode(self, target: PhysicalMode) -> None:
        """Perform an explicit physical-mode transition or reject it."""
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
        previous = self.physical_mode
        self.physical_mode = target
        self._mark_observation_changed()
        self._emit(
            EventName.PHYSICAL_MODE_TRANSITION,
            {"from_mode": previous, "to_mode": target},
        )

    def boot_complete(self) -> None:
        """Advance from boot checks to disabled state."""
        self.transition_workflow(WorkflowState.DISABLED)

    def record_run_seed(self, seed: int) -> None:
        """Record the fixed simulation seed used to produce an event artifact."""
        if seed < 0:
            msg = "simulation seed must be non-negative"
            raise ValueError(msg)
        self._emit(EventName.RUN_STARTED, {"seed": seed})

    def enable_manual(self) -> None:
        """Enable local manual authority from the disabled state."""
        self.transition_workflow(WorkflowState.MANUAL)

    def enter_mobility(self) -> None:
        """Enter the physical mode that permits chassis driving."""
        self.transition_physical_mode(PhysicalMode.MOBILITY)

    def raise_fault(self, fault: RuntimeFault) -> None:
        """Enter the fault workflow and physical lockout using a stable fault code."""
        if self.workflow_state not in {WorkflowState.FAULT, WorkflowState.E_STOP}:
            self.transition_workflow(WorkflowState.FAULT)
        if self.physical_mode is not PhysicalMode.FAULT_LOCKOUT:
            previous = self.physical_mode
            self.physical_mode = PhysicalMode.FAULT_LOCKOUT
            self._mark_observation_changed()
            self._emit(
                EventName.PHYSICAL_MODE_TRANSITION,
                {"from_mode": previous, "to_mode": PhysicalMode.FAULT_LOCKOUT},
            )
        self._emit(
            EventName.FAULT,
            {"fault_code": fault.code, "occurred_at_s": fault.occurred_at_s},
        )

    def activate_e_stop(self) -> None:
        """Apply the highest-priority workflow state for the initial runtime model."""
        if self.workflow_state is not WorkflowState.E_STOP:
            self.transition_workflow(WorkflowState.E_STOP)
        self._emit(EventName.E_STOP, {"active": True})

    def execute_drive(
        self, command: DriveVelocityCommand
    ) -> CommandResult | CommandRejectionReason:
        """Authorize and, only on success, forward a bounded drive command."""
        rejection = self.safety_gate.authorize(command, self.observation())
        if rejection is not None:
            self._emit(
                EventName.COMMAND_REJECTED,
                {"command_sequence_id": command.sequence_id, "reason": rejection},
            )
            return rejection

        self._emit(
            EventName.COMMAND_ACCEPTED,
            {
                "command_sequence_id": command.sequence_id,
                "linear_velocity_mps": command.linear_velocity_mps,
                "angular_velocity_radps": command.angular_velocity_radps,
            },
        )
        result = self.environment.execute_drive(command)
        self._emit(
            EventName.COMMAND_RESULT,
            {
                "command_sequence_id": result.command_sequence_id,
                "completed_at_s": result.completed_at_s,
                "applied_linear_velocity_mps": result.applied_linear_velocity_mps,
                "applied_angular_velocity_radps": result.applied_angular_velocity_radps,
            },
        )
        return result

    def _emit(
        self, event_name: EventName, fields: dict[str, str | int | float | bool]
    ) -> None:
        """Emit a runtime event at the current simulation timestamp."""
        self.event_log.emit(event_name, self.clock.now_s, fields)

    def _mark_observation_changed(self) -> None:
        """Advance the observation revision after a material state change."""
        self.observation_sequence_id += 1
