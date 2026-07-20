"""Stable contracts and bounds for deterministic window cleaning."""

from dataclasses import dataclass
from enum import StrEnum

from robot_cleaner.policy.pane_cleaning import WaterState

MINIMUM_CONTACT_COMPRESSION_M = 0.002
MAXIMUM_CONTACT_COMPRESSION_M = 0.020
TARGET_CONTACT_COMPRESSION_M = 0.010
CONTACT_TARGET_TOLERANCE_M = 0.001
CONTACT_REGULATION_MINIMUM_M = 0.005
CONTACT_REGULATION_MAXIMUM_M = 0.015
CONTACT_TANGENTIAL_TOLERANCE_M = 0.005
CONTACT_APPROACH_WAYPOINT_SPACING_M = 0.005
CONTACT_MOTION_WAYPOINT_SPACING_M = 0.050
MAXIMUM_CONTACT_RECOVERY_ATTEMPTS = 2
MAXIMUM_CONTACT_RELEASE_STEPS = 12
CONTACT_SETTLE_HOLD_S = 0.5
type HeadPosition = tuple[float, float, float]


class WindowCleaningPhase(StrEnum):
    """Observable task phases, including contact recovery."""

    IDLE = "IDLE"
    STABILIZING = "STABILIZING"
    ALIGNING_BACKOFF = "ALIGNING_BACKOFF"
    ACQUIRING_CONTACT = "ACQUIRING_CONTACT"
    ENABLING_WATER = "ENABLING_WATER"
    CLEANING = "CLEANING"
    DISABLING_WATER_FOR_CONTACT_RECOVERY = "DISABLING_WATER_FOR_CONTACT_RECOVERY"
    RECOVERING_CONTACT = "RECOVERING_CONTACT"
    DISABLING_WATER = "DISABLING_WATER"
    BACKING_OFF = "BACKING_OFF"
    TRANSITING_PANEL = "TRANSITING_PANEL"
    RETRACTING = "RETRACTING"
    PAUSED = "PAUSED"
    E_STOPPED = "E_STOPPED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class WindowCleaningResult:
    """Separated plan and measured terminal-pose evidence for one window."""

    window_id: str
    planned_coverage_ratio: float
    measured_executed_coverage_ratio: float
    confirmed_stroke_count: int
    confirmed_top_stroke_count: int
    panel_transition_count: int
    water_state: WaterState
