"""Explicit valid transitions for workflow state and physical mode."""

from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
    WorkflowState,
)

WORKFLOW_TRANSITIONS: dict[WorkflowState, frozenset[WorkflowState]] = {
    WorkflowState.BOOTING: frozenset({WorkflowState.DISABLED, WorkflowState.E_STOP}),
    WorkflowState.DISABLED: frozenset({WorkflowState.MANUAL, WorkflowState.E_STOP}),
    WorkflowState.MANUAL: frozenset(
        {
            WorkflowState.ASSISTED,
            WorkflowState.PAUSED,
            WorkflowState.FAULT,
            WorkflowState.E_STOP,
        }
    ),
    WorkflowState.ASSISTED: frozenset(
        {
            WorkflowState.MANUAL,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.PAUSED,
            WorkflowState.FAULT,
            WorkflowState.E_STOP,
        }
    ),
    WorkflowState.READY_TO_CLEAN: frozenset(
        {
            WorkflowState.CLEANING,
            WorkflowState.PAUSED,
            WorkflowState.FAULT,
            WorkflowState.E_STOP,
        }
    ),
    WorkflowState.CLEANING: frozenset(
        {
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.PAUSED,
            WorkflowState.FAULT,
            WorkflowState.E_STOP,
        }
    ),
    WorkflowState.PAUSED: frozenset(
        {WorkflowState.MANUAL, WorkflowState.READY_TO_CLEAN, WorkflowState.E_STOP}
    ),
    WorkflowState.FAULT: frozenset({WorkflowState.DISABLED, WorkflowState.E_STOP}),
    WorkflowState.E_STOP: frozenset({WorkflowState.DISABLED}),
}

PHYSICAL_MODE_TRANSITIONS: dict[PhysicalMode, frozenset[PhysicalMode]] = {
    PhysicalMode.TRANSPORT: frozenset(
        {PhysicalMode.MOBILITY, PhysicalMode.FAULT_LOCKOUT}
    ),
    PhysicalMode.MOBILITY: frozenset(
        {
            PhysicalMode.STABILIZING,
            PhysicalMode.CONTROLLED_RECOVERY,
            PhysicalMode.FAULT_LOCKOUT,
        }
    ),
    PhysicalMode.STABILIZING: frozenset(
        {
            PhysicalMode.MOBILITY,
            PhysicalMode.MAST_OPERATION,
            PhysicalMode.CONTROLLED_RECOVERY,
            PhysicalMode.FAULT_LOCKOUT,
        }
    ),
    PhysicalMode.MAST_OPERATION: frozenset(
        {
            PhysicalMode.STABILIZING,
            PhysicalMode.CONTROLLED_RECOVERY,
            PhysicalMode.FAULT_LOCKOUT,
        }
    ),
    PhysicalMode.CONTROLLED_RECOVERY: frozenset(
        {PhysicalMode.MOBILITY, PhysicalMode.STABILIZING, PhysicalMode.FAULT_LOCKOUT}
    ),
    PhysicalMode.FAULT_LOCKOUT: frozenset({PhysicalMode.TRANSPORT}),
}


def is_valid_workflow_transition(current: WorkflowState, target: WorkflowState) -> bool:
    """Return whether a requested workflow transition is explicitly permitted."""
    return target in WORKFLOW_TRANSITIONS[current]


def is_valid_physical_mode_transition(
    current: PhysicalMode, target: PhysicalMode
) -> bool:
    """Return whether a requested physical-mode transition is explicitly permitted."""
    return target in PHYSICAL_MODE_TRANSITIONS[current]
