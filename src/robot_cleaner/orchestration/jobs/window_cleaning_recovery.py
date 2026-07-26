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
        measured_compression_m = (
            self.contact_compression_provider()
            if self.contact_compression_provider is not None
            else None
        )
        # Terminate the release on the compression criterion, not on positional
        # arrival. The documented behaviour is to back the normal command away
        # "until compression is at or below the 10 mm target", and compression is
        # the quantity the release exists to change. Judging it by arrival
        # instead asks the extension axis to hold a position error it cannot:
        # the flexible mast trails its command by 8-31 mm under load, so an
        # absolute retreat demanded ~26 mm when 200 N against an 80 kN/m gain
        # holds only 2.5 mm, and the loop drained its budget at 0.2 mm/step.
        if (
            measured_compression_m is not None
            and measured_compression_m <= self.target_contact_compression_m
        ):
            self._finish_contact_release()
            return
        if self._contact_release_normal_steps >= (
            self.maximum_contact_release_normal_steps
        ):
            offset_y_m, offset_z_m = self._contact_tangent_command_offset_m
            self._pause(
                CleaningFaultCode.MOTION_FEEDBACK_INVALID,
                "brush did not release to the target compression within the "
                "bounded guarded normal-step budget "
                f"(compression_m={measured_compression_m or 0.0:.4f} "
                f"normal_steps={self._contact_release_normal_steps} "
                f"tangent_offset_y_m={offset_y_m:.4f} "
                f"tangent_offset_z_m={offset_z_m:.4f})",
            )
            return
        # Retreat one guarded step from the *current* normal command rather than
        # solving an absolute depth. Each step is small enough for the loaded
        # mast to follow, and repeated steps compose into as much release as the
        # measured compression actually calls for.
        nominal_head_m = self.window_provider.contact_head_target_for(
            self._required_target(), point, self._current_stroke().surface
        )
        current_normal_m = (
            self._contact_normal_head_m
            if self._contact_normal_head_m is not None
            else nominal_head_m[0]
        )
        # Hold one retreat target across the calls it takes to land, then advance.
        # `_execute_safe_mast` can need several calls for one step, and those
        # continuation calls must re-issue the *same* target: recomputing a fresh
        # retreat on each would walk the command away from the head, which is how
        # run03 counted four steps against a target frozen at one and shed 1.6 mm
        # instead of 20 mm. The hold is bounded because a step that never reports
        # completion must not stall the release: run04 spun 263 calls on step 1
        # when the latch waited for a completion that never came. After
        # `maximum_contact_release_hold_calls` the command advances regardless, so
        # the release always makes progress or spends its budget and faults.
        if self._pending_correction_pose is None:
            if (
                not self._contact_release_in_flight
                or self._contact_release_hold_calls
                >= self.maximum_contact_release_hold_calls
            ):
                self._contact_release_normal_steps += 1
                self._contact_normal_head_m = (
                    current_normal_m - self.contact_release_step_m
                )
                self._contact_release_in_flight = True
                self._contact_release_hold_calls = 0
            else:
                self._contact_release_hold_calls += 1
        desired_head_m = (
            self._contact_normal_head_m
            if self._contact_normal_head_m is not None
            else current_normal_m - self.contact_release_step_m,
            *nominal_head_m[1:],
        )
        head_target = cleaning_support.apply_tangent_offset(
            desired_head_m, self._contact_tangent_command_offset_m
        )
        measured = self._last_measured_head_m
        self.runtime.event_log.emit(
            EventName.CLEANING_CONTACT_SAMPLE,
            self.runtime.clock.now_s,
            {
                "phase": self.phase,
                "brush_compression_m": measured_compression_m or 0.0,
                "recovery_direction": self._contact_recovery_direction,
                "release_step": self._contact_release_steps,
                "release_normal_step": self._contact_release_normal_steps,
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
            # This retreat has landed. Release the hold so the next call issues a
            # fresh step; the lock keeps the retreated command so the next step
            # composes from it rather than restoring glass depth.
            self._contact_release_in_flight = False
            self._contact_release_hold_calls = 0

    def _finish_contact_release(self: WindowCleaningWorkflow) -> None:
        """Hand a completed release over to the re-acquisition half."""
        # Hand the remaining budget to re-acquisition rather than carrying the
        # spent count forward, and drop the retreated normal lock so the next
        # acquisition re-establishes depth from the nominal contact target.
        self._contact_release_steps = 0
        self._contact_release_normal_steps = 0
        self._contact_release_in_flight = False
        self._contact_release_hold_calls = 0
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
            self._contact_release_normal_steps = 0
            self._contact_release_in_flight = False
            self._contact_release_hold_calls = 0
            self._transition(WindowCleaningPhase.ENABLING_WATER)

    def _disable_water_for_contact_recovery(self: WindowCleaningWorkflow) -> None:
        if not self._execute_water(False):
            return
        self.runtime.transition_workflow(WorkflowState.READY_TO_CLEAN)
        self._contact_release_steps = 0
        self._contact_release_normal_steps = 0
        self._contact_release_in_flight = False
        self._contact_release_hold_calls = 0
        # Keep the locked normal for an over-compression release: it is the
        # command the guarded retreat steps down from. Clearing it would restore
        # the nominal glass depth and push the brush back in, which is the
        # opposite of a release. Re-acquisition clears it on success.
        if self._contact_recovery_direction >= 0:
            self._contact_normal_head_m = None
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
        measured_tangent_m: tuple[float, float] | None = None,
        desired_tangent_m: tuple[float, float] | None = None,
    ) -> None:
        """Log one compression sample with the normals that produced it.

        Compression alone cannot distinguish a retreating command from a
        structure yielding under sustained load, and that ambiguity is exactly
        what blocks diagnosing a decaying contact.

        The measured pane-tangent pair is recorded because every other field here
        is normal-axis. Without it the log says how hard the brush pressed but
        never where, so an independent reviewer cannot tell whether the swept area
        matches the plan -- coverage can only be recomputed from the commands that
        were issued, which is not evidence that the glass was reached.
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
                "measured_tangent_y_m": (
                    measured_tangent_m[0] if measured_tangent_m is not None else None
                ),
                "measured_tangent_z_m": (
                    measured_tangent_m[1] if measured_tangent_m is not None else None
                ),
                # Log the desired pair too. Recording only the measured position
                # leaves the executor's own 5 mm tangential acceptance check
                # unverifiable from evidence: an observer can see where the brush
                # was but not where it was asked to be, so a large lateral
                # shortfall cannot be told from correct tracking of a short
                # command.
                "desired_tangent_y_m": (
                    desired_tangent_m[0] if desired_tangent_m is not None else None
                ),
                "desired_tangent_z_m": (
                    desired_tangent_m[1] if desired_tangent_m is not None else None
                ),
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
