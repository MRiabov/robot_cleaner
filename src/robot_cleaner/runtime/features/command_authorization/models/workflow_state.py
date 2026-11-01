"""Workflow state and physical-mode contracts."""

from enum import StrEnum


class WorkflowState(StrEnum):
    """The job-control workflow state visible to every control source and to policy."""

    BOOTING = "BOOTING"
    DISABLED = "DISABLED"
    MANUAL = "MANUAL"
    ASSISTED = "ASSISTED"
    READY_TO_CLEAN = "READY_TO_CLEAN"
    CLEANING = "CLEANING"
    PAUSED = "PAUSED"
    FAULT = "FAULT"
    E_STOP = "E_STOP"


class PhysicalMode(StrEnum):
    """The mutually exclusive physical motion configuration."""

    TRANSPORT = "TRANSPORT"
    MOBILITY = "MOBILITY"
    STABILIZING = "STABILIZING"
    MAST_OPERATION = "MAST_OPERATION"
    CONTROLLED_RECOVERY = "CONTROLLED_RECOVERY"
    FAULT_LOCKOUT = "FAULT_LOCKOUT"
