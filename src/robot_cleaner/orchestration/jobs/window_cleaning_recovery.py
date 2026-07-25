"""Water-off normal-contact recovery for the window-cleaning workflow."""

from __future__ import annotations

from typing import TYPE_CHECKING

import robot_cleaner.orchestration.jobs.window_cleaning_support as cleaning_support
from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.contracts.control.faults import CleaningFaultCode
from robot_cleaner.contracts.control.state import WorkflowState
from robot_cleaner.contracts.jobs.cleaning import PanePoint
from robot_cleaner.orchestration.jobs.window_cleaning_contracts import (
    WindowCleaningPhase,
)

if TYPE_CHECKING:
    from robot_cleaner.orchestration.jobs.window_cleaning import (
        WindowCleaningWorkflow,
    )


class WindowContactRecoveryMixin:
    """Implement bounded water-off recovery without owning workflow state."""

    def _recover_contact(self: WindowCleaningWorkflow) -> None:
        if self._contact_recovery_direction < 0:
            self._reset_contact_at(self._current_waypoint())
            return
        # Re-acquisition is bounded on the same budget as release. Without this
        # the loop is unbounded whenever the brush cannot reach the acquisition
        # threshold: `_reset_contact_at` owns the only other increment, and it
        # is unreachable while the direction is non-negative, so a brush that
        # stalls just short of the threshold retries forever instead of
        # faulting. Budget is spent per re-acquisition attempt, not per motion
        # step, so an in-flight correction does not consume it.
        if self._pending_correction_pose is None:
            if self._contact_release_steps >= self.maximum_contact_release_steps:
                self._pause(
                    CleaningFaultCode.CONTACT_LOSS,
                    "brush did not regain the acquisition compression within the "
                    "bounded recovery budget",
                )
                return
            self._contact_release_steps += 1
        self._acquire_contact_at(self._current_waypoint())

    def _reset_contact_at(self: WindowCleaningWorkflow, point: PanePoint) -> None:
        if self._pending_correction_pose is None:
            if self._contact_release_steps >= self.maximum_contact_release_steps:
                self._pause(
                    CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                    "brush did not reach the bounded full-backoff contact reset",
                )
                return
            self._contact_release_steps += 1
        desired_head_m = self.window_provider.contact_reset_head_target_for(
            self._required_target(), point
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        if self._execute_safe_mast(
            self.window_provider.pose_for_head_target(head_target),
            self._current_stroke().contact_region_id,
            head_target,
            contact_motion=False,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
        ):
            self._contact_recovery_direction = 1
            self._contact_normal_head_m = None

    def _acquire_contact_at(self: WindowCleaningWorkflow, point: PanePoint) -> None:
        stroke = self._current_stroke()
        desired_head_m = self.window_provider.contact_head_target_for(
            self._required_target(), point, stroke.surface
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        if self._execute_safe_mast(
            self.window_provider.pose_for_head_target(head_target),
            stroke.contact_region_id,
            head_target,
            contact_motion=True,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
            desired_head_target_m=desired_head_m,
        ):
            self._contact_recovery_direction = 0
            # A recovery that actually re-seated the brush is progress, so it
            # must not count against the budget. The PBD brush relaxes under
            # sustained load (volume_relaxation 0.2), so compression creeps
            # down continuously and needs correcting many times across a
            # stroke. The budget previously reset only on a waypoint advance,
            # which itself requires holding compression -- so creep exhausted
            # the two attempts, the waypoint never advanced, the budget never
            # reset, and the panel deadlocked. Resetting on success keeps the
            # budget meaningful for a brush that genuinely cannot re-seat.
            self._contact_recovery_attempts = 0
            self._contact_release_steps = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _disable_water_for_contact_recovery(self: WindowCleaningWorkflow) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._contact_normal_head_m = None
        self._contact_release_steps = 0
        self._transition(WindowCleaningPhase.RECOVERING_CONTACT)

    def _begin_contact_recovery(
        self: WindowCleaningWorkflow, *, direction: int
    ) -> None:
        self._contact_recovery_attempts += 1
        self._clear_pending_correction()
        self._contact_recovery_direction = direction
        self._transition(WindowCleaningPhase.DISABLING_WATER_FOR_CONTACT_RECOVERY)

    def _record_contact_sample(
        self: WindowCleaningWorkflow,
        compression_m: float,
        *,
        commanded_normal_m: float | None = None,
        measured_normal_m: float | None = None,
    ) -> None:
        """Log one compression sample with the normals that produced it.

        Compression alone cannot distinguish a retreating command from a
        structure yielding under sustained load, and that ambiguity is exactly
        what blocks diagnosing a decaying contact.
        """
        self.runtime.event_log.emit(
            EventName.CLEANING_CONTACT_SAMPLE,
            self.runtime.clock.now_s,
            {
                "phase": self.phase,
                "brush_compression_m": compression_m,
                "recovery_direction": self._contact_recovery_direction,
                "release_step": self._contact_release_steps,
                "commanded_normal_m": commanded_normal_m,
                "measured_normal_m": measured_normal_m,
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
