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
                # Name what the reset was chasing. The bare message cannot
                # distinguish "budget started short" from "target unreachable",
                # and the reset path emits no contact samples, so a failure here
                # is otherwise opaque. The tangent offset is included because it
                # is accumulated during CLEANING and only cleared on entry to
                # ACQUIRING_CONTACT -- never on entry to RECOVERING_CONTACT --
                # so a stale cleaning-phase correction can ride into a backoff.
                offset_y_m, offset_z_m = self._contact_tangent_command_offset_m
                self._pause(
                    CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                    "brush did not reach the bounded full-backoff contact reset "
                    f"(tangent_offset_y_m={offset_y_m:.4f} "
                    f"tangent_offset_z_m={offset_z_m:.4f} "
                    f"release_steps={self._contact_release_steps})",
                )
                return
            self._contact_release_steps += 1
        # Size the retreat to what the brush is actually carrying. A fixed
        # fraction of the commanded depth releases 11.6 mm, which cannot clear a
        # measured 17.9 mm, so the release loop never regains the band.
        measured_compression_m = (
            self.contact_compression_provider()
            if self.contact_compression_provider is not None
            else None
        )
        desired_head_m = self.window_provider.contact_reset_head_target_for(
            self._required_target(), point, measured_compression_m
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        # Record what the retreat is asking for against where the head actually
        # is. All policy-level causes of a failed reset are eliminated (clean
        # target, measurement-sized retreat, full budget) and this path emits no
        # contact samples, so this is the only way to tell a head that moves and
        # stops short -- an arrival-tolerance problem -- from a head that does
        # not move at all, which would be mast retraction authority against the
        # loaded brush.
        measured = self._last_measured_head_m
        self.runtime.event_log.emit(
            EventName.CLEANING_CONTACT_SAMPLE,
            self.runtime.clock.now_s,
            {
                "phase": self.phase,
                "brush_compression_m": measured_compression_m or 0.0,
                "recovery_direction": self._contact_recovery_direction,
                "release_step": self._contact_release_steps,
                "reset_target_x_m": head_target[0],
                "reset_measured_x_m": measured[0] if measured is not None else None,
            },
        )
        if self._execute_safe_mast(
            self.window_provider.pose_for_head_target(head_target),
            self._current_stroke().contact_region_id,
            head_target,
            contact_motion=False,
            waypoint_spacing_m=self.contact_approach_waypoint_spacing_m,
        ):
            # The release half of the recovery is done; hand its remaining
            # budget to the re-acquisition half rather than carrying the spent
            # count forward.
            self._contact_release_steps = 0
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
            # Clear the release budget on a *successful* re-acquisition. It is
            # otherwise only reset when entering recovery, so a recovery that
            # succeeded after N steps leaves the counter at N: run8 cleaned for
            # 70 s with release_step stuck at 18, so the next recovery began
            # with 14 of its 32 steps already spent and paused on the bounded
            # full-backoff reset. A budget is meant to bound one recovery, not
            # to accumulate across successful ones.
            self._contact_release_steps = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _disable_water_for_contact_recovery(self: WindowCleaningWorkflow) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._contact_normal_head_m = None
        self._contact_release_steps = 0
        # Drop the tangential command compensation accumulated while cleaning.
        # It is a correction for tracking error against a *cleaning* waypoint
        # and is meaningless against a backoff target, but it was only cleared
        # on entry to ACQUIRING_CONTACT. Measured at the run-12 fault it had
        # reached 48.8 mm in y -- nearly ten times the 5 mm tangential
        # tolerance -- so the reset target was displaced far outside what
        # arrival will accept and the release could never confirm, whatever the
        # retreat depth.
        self._contact_tangent_command_offset_m = (0.0, 0.0)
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
        # Confirm a soft-band excursion on consecutive samples before paying for
        # a full recovery cycle. Measured compression is noisy at the scale of
        # the band itself -- a healthy stroke sampled 10.6, 10.4, 8.7, 8.9, 5.8,
        # 8.5, 7.5 mm -- so a single dip is not evidence that contact is lost,
        # and reacting to one costs water-off, backoff and re-acquisition. The
        # 2-20 mm hard limits are unaffected and still pause on the first
        # sample; this only governs the soft 5-15 mm regulation band.
        if compression_m < self.contact_regulation_minimum_m:
            if not self._contact_regulation_excursion_confirmed(low=True):
                return False
            self._begin_contact_recovery(direction=1)
            return True
        if compression_m > self.contact_regulation_maximum_m:
            if not self._contact_regulation_excursion_confirmed(low=False):
                return False
            self._begin_contact_recovery(direction=-1)
            return True
        self._contact_regulation_excursion = None
        return False

    def _contact_regulation_excursion_confirmed(
        self: WindowCleaningWorkflow, *, low: bool
    ) -> bool:
        """Return whether the same-side excursion has now repeated."""
        if self._contact_regulation_excursion != low:
            self._contact_regulation_excursion = low
            return False
        self._contact_regulation_excursion = None
        return True
