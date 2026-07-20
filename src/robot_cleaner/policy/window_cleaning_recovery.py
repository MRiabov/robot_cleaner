"""Water-off normal-contact recovery for the window-cleaning workflow."""

from __future__ import annotations

from typing import TYPE_CHECKING

from robot_cleaner.domain.cleaning import PanePoint
from robot_cleaner.domain.commands import CommandAuthority, MastVelocityCommand
from robot_cleaner.domain.events import EventName
from robot_cleaner.domain.faults import CleaningFaultCode
from robot_cleaner.domain.results import ActuatorCommandResult, CommandResultStatus
from robot_cleaner.domain.state import WorkflowState
from robot_cleaner.policy import window_cleaning_support as cleaning_support
from robot_cleaner.policy.window_cleaning_contracts import (
    CONTACT_SETTLE_HOLD_S,
    WindowCleaningPhase,
)

if TYPE_CHECKING:
    from robot_cleaner.policy.window_cleaning import WindowCleaningWorkflow


class WindowContactRecoveryMixin:
    """Implement bounded water-off recovery without owning workflow state."""

    def _recover_contact(self: WindowCleaningWorkflow) -> None:
        if self._contact_recovery_direction < 0:
            self._release_contact_at(self._current_waypoint())
            return
        self._acquire_contact_at(self._current_waypoint())

    def _release_contact_at(self: WindowCleaningWorkflow, point: PanePoint) -> None:
        if getattr(self, "_contact_release_hold_pending", False):
            self._settle_released_contact()
            return
        if self._pending_correction_pose is None:
            if self._contact_release_steps >= self.maximum_contact_release_steps:
                self._pause(
                    CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                    "brush compression did not recover within the release-step budget",
                )
                return
            self._contact_release_steps += 1
        last_pose = self._last_commanded_pose
        if last_pose is None:
            raise RuntimeError("window-cleaning commanded mast pose is unavailable")
        current_head_m = self.window_provider.head_target_for_pose(last_pose)
        tangent_target_m = self.window_provider.contact_head_target_for(
            self._required_target(), point
        )
        desired_head_m = (
            current_head_m[0] - self.contact_approach_waypoint_spacing_m,
            tangent_target_m[1],
            tangent_target_m[2],
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        if self._execute_safe_mast(
            self.window_provider.pose_for_head_target(head_target),
            self._current_stroke().panel_id,
            head_target,
            contact_motion=True,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
            desired_head_target_m=desired_head_m,
        ):
            self._contact_recovery_direction = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)
        elif self.phase is WindowCleaningPhase.RECOVERING_CONTACT:
            self._contact_release_hold_pending = True

    def _settle_released_contact(self: WindowCleaningWorkflow) -> None:
        self._contact_release_hold_pending = False
        result = self.runtime.execute_mast_velocity(
            MastVelocityCommand(
                sequence_id=self._sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=CommandAuthority.AUTONOMY,
                yaw_velocity_radps=0.0,
                elevation_velocity_radps=0.0,
                extension_velocity_mps=0.0,
                hold_duration_s=CONTACT_SETTLE_HOLD_S,
            )
        )
        if not (
            isinstance(result, ActuatorCommandResult)
            and result.status is CommandResultStatus.SUCCEEDED
        ):
            self._pause(
                CleaningFaultCode.ACTUATOR_LIMIT,
                "mast contact-settle hold was rejected",
            )
            return
        compression_m = (
            None
            if self.contact_compression_provider is None
            else self.contact_compression_provider()
        )
        if compression_m is None:
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                "brush compression feedback is unavailable after contact settle",
            )
            return
        self._record_contact_sample(compression_m)
        if compression_m > self.maximum_contact_compression_m:
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                "brush compression exceeds the contact safety bound after settle",
                brush_compression_m=compression_m,
            )
            return
        if compression_m <= self.contact_regulation_maximum_m:
            measured_clearance = self.clearance_gate.authorize_measured_contact(
                at_s=self.runtime.clock.now_s
            )
            if not measured_clearance.safe:
                self._pause_for_clearance(
                    CleaningFaultCode.SAFETY_GATE_REJECTED,
                    measured_clearance,
                    "MOUNTED_CONTACT_CLEARANCE_DENIED_AFTER_SETTLE",
                    correction_attempt=0,
                )
                return
            self._contact_recovery_direction = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _acquire_contact_at(self: WindowCleaningWorkflow, point: PanePoint) -> None:
        stroke = self._current_stroke()
        desired_head_m = self.window_provider.contact_head_target_for(
            self._required_target(), point
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        if self._execute_safe_mast(
            self.window_provider.pose_for_head_target(head_target),
            stroke.panel_id,
            head_target,
            contact_motion=True,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
            desired_head_target_m=desired_head_m,
        ):
            self._contact_recovery_direction = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _disable_water_for_contact_recovery(self: WindowCleaningWorkflow) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._contact_normal_head_m = None
        self._contact_release_steps = 0
        self._contact_release_hold_pending = False
        self._transition(WindowCleaningPhase.RECOVERING_CONTACT)

    def _begin_contact_recovery(
        self: WindowCleaningWorkflow, *, direction: int
    ) -> None:
        self._contact_recovery_attempts += 1
        self._contact_recovery_direction = direction
        self._transition(WindowCleaningPhase.DISABLING_WATER_FOR_CONTACT_RECOVERY)

    def _record_contact_sample(
        self: WindowCleaningWorkflow, compression_m: float
    ) -> None:
        self.runtime.event_log.emit(
            EventName.CLEANING_CONTACT_SAMPLE,
            self.runtime.clock.now_s,
            {
                "phase": self.phase,
                "brush_compression_m": compression_m,
                "recovery_direction": self._contact_recovery_direction,
                "release_step": self._contact_release_steps,
            },
        )

    def _regulate_cleaning_contact(
        self: WindowCleaningWorkflow, compression_m: float
    ) -> bool:
        if (
            self.phase is not WindowCleaningPhase.CLEANING
            or self._contact_recovery_attempts >= self.maximum_contact_recovery_attempts
        ):
            return False
        if compression_m < self.contact_regulation_minimum_m:
            self._begin_contact_recovery(direction=1)
            return True
        if compression_m > self.contact_regulation_maximum_m:
            self._begin_contact_recovery(direction=-1)
            return True
        return False
