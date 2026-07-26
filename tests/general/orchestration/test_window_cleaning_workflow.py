"""Measured execution tests for the top-first multi-panel window workflow."""

from collections.abc import Callable
from dataclasses import dataclass, field

import pytest

from robot_cleaner.contracts.control.commands import MastPositionCommand
from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.contracts.control.faults import CleaningFaultCode
from robot_cleaner.contracts.control.observations import SafetyInputs
from robot_cleaner.contracts.control.results import ActuatorCommandResult
from robot_cleaner.contracts.control.state import PhysicalMode, WorkflowState
from robot_cleaner.contracts.jobs.cleaning import (
    CleaningStrokePhase,
    CleaningStrokeSurface,
    ExteriorMemberInterval,
    MastTargetPose,
    PanePoint,
    WindowGeometry,
    WindowPanelGeometry,
    WindowTarget,
)
from robot_cleaner.orchestration.jobs.window_cleaning import (
    TARGET_CONTACT_COMPRESSION_M,
    WindowCleaningPhase,
    WindowCleaningWorkflow,
)
from robot_cleaner.policy.cleaning.mounted_clearance import (
    FakeMountedClearanceGate,
    MountedClearanceAssessment,
    MountedClearanceGate,
    MountedClearanceReason,
)
from robot_cleaner.policy.cleaning.safety import FakeCleaningSafetyGate
from robot_cleaner.policy.cleaning.window_coverage import TopFirstWindowPlanner
from robot_cleaner.runtime.control.controller import RuntimeController
from robot_cleaner.simulation.adapters.clock import FakeSimulationClock
from robot_cleaner.simulation.adapters.fake import FakeEnvironment


@dataclass(frozen=True)
class LinearWindowProvider:
    target: WindowTarget
    backoff_extension_m: float = 0.62
    contact_reset_extension_m: float = 0.62
    frame_extension_delta_m: float = 0.0

    def target_for(self, window_id: str) -> WindowTarget:
        if window_id != self.target.geometry.window_id:
            raise KeyError(window_id)
        return self.target

    def contact_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> MastTargetPose:
        del target
        return MastTargetPose(
            yaw_rad=(point.x_m - 0.6) * 0.1,
            elevation_rad=0.45 + point.y_m * 0.1,
            extension_m=(
                0.7
                if surface is CleaningStrokeSurface.GLASS
                else 0.7 + self.frame_extension_delta_m
            ),
        )

    def backoff_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> MastTargetPose:
        contact = self.contact_target_for(target, point)
        return contact.model_copy(update={"extension_m": self.backoff_extension_m})

    def contact_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        surface: CleaningStrokeSurface = CleaningStrokeSurface.GLASS,
    ) -> tuple[float, float, float]:
        pose = self.contact_target_for(target, point, surface)
        return (pose.extension_m, pose.yaw_rad, pose.elevation_rad)

    def backoff_head_target_for(
        self, target: WindowTarget, point: PanePoint
    ) -> tuple[float, float, float]:
        pose = self.backoff_target_for(target, point)
        return (pose.extension_m, pose.yaw_rad, pose.elevation_rad)

    def contact_reset_head_target_for(
        self,
        target: WindowTarget,
        point: PanePoint,
        measured_compression_m: float | None = None,
    ) -> tuple[float, float, float]:
        del measured_compression_m
        pose = self.contact_target_for(target, point)
        return (
            self.contact_reset_extension_m,
            pose.yaw_rad,
            pose.elevation_rad,
        )

    def head_target_for_pose(self, pose: MastTargetPose) -> tuple[float, float, float]:
        return (pose.extension_m, pose.yaw_rad, pose.elevation_rad)

    def pose_for_head_target(
        self, head_position_m: tuple[float, float, float]
    ) -> MastTargetPose:
        return MastTargetPose(
            extension_m=head_position_m[0],
            yaw_rad=head_position_m[1],
            elevation_rad=head_position_m[2],
        )

    def compensated_pose_for_head_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        nominal = self.head_target_for_pose(pose)
        compensated = tuple(
            predicted + desired - measured
            for predicted, desired, measured in zip(
                nominal,
                desired_head_position_m,
                measured_head_position_m,
                strict=True,
            )
        )
        return MastTargetPose(
            extension_m=compensated[0],
            yaw_rad=compensated[1],
            elevation_rad=compensated[2],
        )

    def compensated_pose_for_contact_error(
        self,
        pose: MastTargetPose,
        desired_head_position_m: tuple[float, float, float],
        measured_head_position_m: tuple[float, float, float],
    ) -> MastTargetPose:
        nominal = self.head_target_for_pose(pose)
        return MastTargetPose(
            extension_m=nominal[0],
            yaw_rad=(
                nominal[1] + desired_head_position_m[1] - measured_head_position_m[1]
            ),
            elevation_rad=(
                nominal[2] + desired_head_position_m[2] - measured_head_position_m[2]
            ),
        )


@dataclass
class OneCorrectionClearanceGate:
    arrival_count: int = 0
    correction_calls: int = 0

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return self._safe(target_head_position_m)

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del desired_head_position_m, at_s, contact_region_id
        self.correction_calls += 1
        return self._safe(target_head_position_m)

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.arrival_count += 1
        if self.arrival_count == 1:
            measured = (
                target_head_position_m[0] - 0.05,
                target_head_position_m[1],
                target_head_position_m[2],
            )
            return MountedClearanceAssessment(
                parameter_revision="test-correction",
                safe=False,
                reason=MountedClearanceReason.TRACKING_ERROR,
                uncertainty_inflation_m=0.0,
                tracking_error_m=0.05,
                target_head_position_m=target_head_position_m,
                measured_head_position_m=measured,
            )
        return self._safe(target_head_position_m)

    @staticmethod
    def _safe(
        target_head_position_m: tuple[float, float, float],
    ) -> MountedClearanceAssessment:
        return MountedClearanceAssessment(
            parameter_revision="test-correction",
            safe=True,
            uncertainty_inflation_m=0.0,
            target_head_position_m=target_head_position_m,
            measured_head_position_m=target_head_position_m,
        )


@dataclass
class ContactCorrectionClearanceGate:
    arrival_count: int = 0
    correction_targets: list[tuple[float, float, float]] = field(default_factory=list)
    measured_contact_calls: int = 0

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return OneCorrectionClearanceGate._safe(target_head_position_m)

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del desired_head_position_m, at_s, contact_region_id
        self.correction_targets.append(target_head_position_m)
        return OneCorrectionClearanceGate._safe(target_head_position_m)

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.arrival_count += 1
        measured = (
            target_head_position_m[0] - 0.05,
            target_head_position_m[1] - (0.02 if self.arrival_count == 1 else 0.0),
            target_head_position_m[2],
        )
        return MountedClearanceAssessment(
            parameter_revision="test-contact-correction",
            safe=False,
            reason=MountedClearanceReason.TRACKING_ERROR,
            uncertainty_inflation_m=0.0,
            tracking_error_m=(0.05385164807134505 if self.arrival_count == 1 else 0.05),
            target_head_position_m=target_head_position_m,
            measured_head_position_m=measured,
        )

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.measured_contact_calls += 1
        return OneCorrectionClearanceGate._safe((0.0, 0.0, 0.0))


@dataclass
class SafeMeasuredContactGate:
    measured_contact_calls: int = 0

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return OneCorrectionClearanceGate._safe(target_head_position_m)

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del desired_head_position_m, at_s, contact_region_id
        return OneCorrectionClearanceGate._safe(target_head_position_m)

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return OneCorrectionClearanceGate._safe(target_head_position_m)

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.measured_contact_calls += 1
        return OneCorrectionClearanceGate._safe((0.0, 0.0, 0.0))


@dataclass
class PrecommandContactCorrectionGate(SafeMeasuredContactGate):
    correction_targets: list[tuple[float, float, float]] = field(default_factory=list)
    authorization_count: int = 0

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.authorization_count += 1
        if self.authorization_count > 1:
            return OneCorrectionClearanceGate._safe(target_head_position_m)
        measured = (
            target_head_position_m[0] - 0.01,
            target_head_position_m[1] - 0.067,
            target_head_position_m[2] - 0.003,
        )
        return MountedClearanceAssessment(
            parameter_revision="recorded-precommand-tracking",
            safe=False,
            reason=MountedClearanceReason.TRACKING_ERROR,
            uncertainty_inflation_m=0.0,
            tracking_error_m=0.034,
            target_head_position_m=target_head_position_m,
            measured_head_position_m=measured,
        )

    def authorize_correction(
        self,
        target_head_position_m: tuple[float, float, float],
        desired_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        self.correction_targets.append(target_head_position_m)
        return OneCorrectionClearanceGate._safe(desired_head_position_m)


@dataclass
class RecordingRegionClearanceGate(SafeMeasuredContactGate):
    authorized_regions: list[str | None] = field(default_factory=list)
    arrival_regions: list[str | None] = field(default_factory=list)
    measured_contact_regions: list[str | None] = field(default_factory=list)

    def authorize(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        self.authorized_regions.append(contact_region_id)
        return super().authorize(
            target_head_position_m,
            at_s=at_s,
            contact_region_id=contact_region_id,
        )

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        self.arrival_regions.append(contact_region_id)
        return super().confirm_arrival(
            target_head_position_m,
            at_s=at_s,
            contact_region_id=contact_region_id,
        )

    def authorize_measured_contact(
        self, *, at_s: float, contact_region_id: str | None = None
    ) -> MountedClearanceAssessment:
        self.measured_contact_regions.append(contact_region_id)
        return super().authorize_measured_contact(
            at_s=at_s,
            contact_region_id=contact_region_id,
        )


@dataclass
class CompliantHeadClearanceGate(FakeMountedClearanceGate):
    """Report a head that lags along the normal axis, as a real mast does.

    The default fake reports no measured pose at all, so every waypoint is
    discarded and executed coverage is always 0.0 -- true, but it means no test
    exercises the path where contact *is* observed. This gate tracks the command
    perfectly in the pane-tangent axes and lags only along the normal, which is
    what mast compliance actually does: the head follows about 72% of commanded
    normal travel.
    """

    normal_lag_m: float = 0.05

    def confirm_arrival(
        self,
        target_head_position_m: tuple[float, float, float],
        *,
        at_s: float,
        contact_region_id: str | None = None,
    ) -> MountedClearanceAssessment:
        del at_s, contact_region_id
        return self._assessment().model_copy(
            update={
                "measured_head_position_m": (
                    target_head_position_m[0] - self.normal_lag_m,
                    target_head_position_m[1],
                    target_head_position_m[2],
                )
            }
        )


def test_normal_axis_lag_does_not_erase_measured_coverage() -> None:
    """A compliant mast must not read as an uncleaned window.

    Executed coverage filters recorded waypoints against the *tangential*
    tolerance. Storing the full 3-D head residual folded the normal-axis lag into
    that comparison, so waypoints that had already passed the tangential check
    were dropped from the coverage denominator. Two 37/37 GPU runs of the same
    configuration scored 0.1413 and 0.1803 that way -- unstable between identical
    runs, because it measured compliance rather than sweep.

    The lag here (50 mm) deliberately exceeds the tangential tolerance, so this
    test fails outright on the old behaviour.
    """
    workflow, _ = make_workflow(
        clearance_gate=CompliantHeadClearanceGate(),
        # Without a compression provider the whole measured-contact branch is
        # inert, so the general tier never reaches the code that records swept
        # waypoints at all. Report a compression inside the regulation band.
        contact_compression_provider=lambda: TARGET_CONTACT_COMPRESSION_M,
    )
    for _ in range(800):
        if workflow.phase is WindowCleaningPhase.COMPLETED:
            break
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    assert workflow.phase is WindowCleaningPhase.COMPLETED
    result = workflow.result()
    assert result.confirmed_stroke_count == len(workflow.plan.strokes)  # type: ignore[union-attr]
    # The sweep is complete and tangential tracking is exact, so coverage must
    # reflect the plan rather than collapsing toward zero.
    assert result.measured_executed_coverage_ratio > 0.75


def make_workflow(
    clearance_gate: MountedClearanceGate | None = None,
    contact_compression_provider: Callable[[], float | None] | None = None,
) -> tuple[WindowCleaningWorkflow, FakeEnvironment]:
    clock = FakeSimulationClock()
    environment = FakeEnvironment(clock=clock, command_duration_s=0.01)
    runtime = RuntimeController(
        environment=environment,
        clock=clock,
        safety_inputs=SafetyInputs(observed_at_s=clock.now_s),
    )
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(
        SafetyInputs(
            observed_at_s=clock.now_s,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=True,
            left_support_load_n=60.0,
            right_support_load_n=60.0,
        )
    )
    runtime.transition_workflow(WorkflowState.ASSISTED)
    geometry = WindowGeometry(
        window_id="house.window.front.left",
        frame_id="house.window.front.left.frame",
        width_m=1.268,
        height_m=1.43,
        panels=(
            WindowPanelGeometry(
                panel_id="left", lower_x_m=0.0, upper_x_m=0.81124, upper_y_m=1.43
            ),
            WindowPanelGeometry(
                panel_id="right",
                lower_x_m=0.88624,
                upper_x_m=1.268,
                upper_y_m=1.43,
            ),
        ),
        exterior_members=(
            ExteriorMemberInterval(
                member_id="mullion", lower_x_m=0.81124, upper_x_m=0.88624
            ),
        ),
    )
    target = WindowTarget(
        geometry=geometry,
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.5, extension_m=0.62
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
    workflow = WindowCleaningWorkflow(
        runtime=runtime,
        window_provider=LinearWindowProvider(target),
        safety_gate=FakeCleaningSafetyGate(),
        planner=TopFirstWindowPlanner(brush_width_m=0.35, brush_height_m=0.12),
        clearance_gate=clearance_gate or FakeMountedClearanceGate(),
        contact_compression_provider=contact_compression_provider,
    )
    workflow.start(geometry.window_id)
    return workflow, environment


def test_window_executes_all_window_wide_top_first_strokes() -> None:
    workflow, environment = make_workflow()
    mast_water_states: list[tuple[float, bool]] = []
    execute_mast = environment.execute_mast

    def record_water_state(command: MastPositionCommand) -> ActuatorCommandResult:
        extension_m = command.extension_m
        mast_water_states.append((extension_m, environment.water_enabled))
        return execute_mast(command)

    environment.execute_mast = record_water_state  # type: ignore[method-assign]
    for _ in range(800):
        if workflow.phase is WindowCleaningPhase.COMPLETED:
            break
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        command_count = len(environment.received_mast_commands)
        workflow.advance()
        assert len(environment.received_mast_commands) - command_count <= 1

    assert workflow.phase is WindowCleaningPhase.COMPLETED
    result = workflow.result()
    # Zero, and that is the point. Executed coverage is now measured from the
    # waypoints where contact was *observed*, and this fake clearance gate
    # reports no measured head position, so nothing is ever confirmed swept. A
    # plan-derived metric scored this same run 0.969 -- it could not tell a
    # complete sweep from a simulated one that never touched glass. The planned
    # ratio still reflects the intended path.
    assert result.measured_executed_coverage_ratio == 0.0
    assert result.planned_coverage_ratio == pytest.approx(1.0)
    assert result.confirmed_stroke_count == len(workflow.plan.strokes)  # type: ignore[union-attr]
    assert result.confirmed_top_stroke_count > 0
    assert result.panel_transition_count > 0
    assert environment.water_enabled is False
    assert all(
        water_enabled is False
        for extension_m, water_enabled in mast_water_states
        if extension_m == 0.62
    )
    assert [command.enabled for command in environment.received_water_commands].count(
        True
    ) == result.panel_transition_count + 1


def test_window_passes_frame_contact_region_to_mounted_clearance() -> None:
    workflow, _environment = make_workflow()
    gate = RecordingRegionClearanceGate()
    workflow.clearance_gate = gate
    workflow.contact_compression_provider = lambda: 0.010

    assert workflow.plan is not None
    assert workflow.plan.strokes[0].phase is CleaningStrokePhase.TOP_FRAME_PASS
    for _ in range(200):
        if workflow.confirmed_stroke_count >= workflow.plan.top_sweep_count:
            break
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    assert workflow.confirmed_stroke_count == workflow.plan.top_sweep_count
    assert gate.authorized_regions
    assert gate.arrival_regions
    assert set(gate.authorized_regions) == {workflow.target.geometry.frame_id}  # type: ignore[union-attr]
    assert set(gate.arrival_regions) == {workflow.target.geometry.frame_id}  # type: ignore[union-attr]
    assert set(gate.measured_contact_regions) == {workflow.target.geometry.frame_id}  # type: ignore[union-attr]


def test_initial_alignment_lifts_before_extending_toward_the_facade() -> None:
    workflow, environment = make_workflow()

    workflow.advance()
    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.ALIGNING_BACKOFF
    assert len(environment.received_mast_commands) == 1
    first = environment.received_mast_commands[0]
    assert first.extension_m == 0.0
    assert first.yaw_rad == 0.0
    assert first.elevation_rad > workflow.target.retracted_pose.elevation_rad  # type: ignore[union-attr]


def test_window_applies_one_bounded_cartesian_feedback_correction() -> None:
    workflow, environment = make_workflow()
    gate = OneCorrectionClearanceGate()
    workflow.clearance_gate = gate

    for _ in range(800):
        if workflow.phase is WindowCleaningPhase.COMPLETED:
            break
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        command_count = len(environment.received_mast_commands)
        workflow.advance()
        assert len(environment.received_mast_commands) - command_count <= 1

    assert workflow.phase is WindowCleaningPhase.COMPLETED
    assert gate.correction_calls == 1
    assert len(environment.received_mast_commands) > len(workflow.plan.strokes)  # type: ignore[union-attr]


def test_contact_feedback_corrects_tangent_without_pushing_normal_depth() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    gate = ContactCorrectionClearanceGate()
    workflow.clearance_gate = gate
    workflow.contact_compression_provider = lambda: 0.010
    command_count = len(environment.received_mast_commands)

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.ACQUIRING_CONTACT
    workflow.advance()

    contact_commands = environment.received_mast_commands[command_count:]
    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert len(contact_commands) == 2
    assert contact_commands[1].extension_m == pytest.approx(
        contact_commands[0].extension_m
    )
    assert contact_commands[1].yaw_rad == pytest.approx(
        contact_commands[0].yaw_rad + 0.02
    )
    assert gate.correction_targets[0][0] == pytest.approx(
        contact_commands[0].extension_m
    )
    assert gate.measured_contact_calls == 1


def test_precommand_contact_tracking_error_queues_tangent_only_correction() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    gate = PrecommandContactCorrectionGate()
    workflow.clearance_gate = gate
    workflow.contact_compression_provider = lambda: 0.010
    command_count = len(environment.received_mast_commands)

    workflow.advance()
    assert len(environment.received_mast_commands) == command_count
    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert len(environment.received_mast_commands) == command_count + 1
    assert gate.correction_targets[0][0] == pytest.approx(0.625)
    assert environment.received_mast_commands[-1].extension_m == pytest.approx(0.625)


def test_low_compression_clears_correction_and_preserves_tangent_compensation() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    gate = PrecommandContactCorrectionGate()
    workflow.clearance_gate = gate
    compressions = iter((0.001, 0.010))
    workflow.contact_compression_provider = lambda: next(compressions)
    command_count = len(environment.received_mast_commands)

    workflow.advance()
    workflow.advance()
    correction = environment.received_mast_commands[-1]
    assert workflow.phase is WindowCleaningPhase.ACQUIRING_CONTACT
    workflow.advance()

    contact_commands = environment.received_mast_commands[command_count:]
    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert len(contact_commands) == 2
    assert contact_commands[-1].extension_m > correction.extension_m
    assert contact_commands[-1].yaw_rad == pytest.approx(correction.yaw_rad)
    assert gate.authorization_count == 2


def test_contact_acquisition_stops_at_first_valid_fine_approach_sample() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    gate = SafeMeasuredContactGate()
    workflow.clearance_gate = gate
    workflow.contact_compression_provider = lambda: 0.010
    command_count = len(environment.received_mast_commands)
    backoff_command = environment.received_mast_commands[-1]
    target = workflow.window_provider.contact_target_for(  # type: ignore[attr-defined]
        workflow.target,  # type: ignore[arg-type]
        workflow.plan.strokes[0].start,  # type: ignore[union-attr]
    )

    workflow.advance()

    approach_commands = environment.received_mast_commands[command_count:]
    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert len(approach_commands) == 1
    assert approach_commands[0].extension_m < target.extension_m
    assert approach_commands[
        0
    ].extension_m - backoff_command.extension_m == pytest.approx(0.005)
    assert gate.measured_contact_calls == 1


def test_contact_acquisition_advances_to_tolerance_bounded_nominal_target() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    compressions = iter((0.005, 0.009))
    workflow.contact_compression_provider = lambda: next(compressions)
    command_count = len(environment.received_mast_commands)

    workflow.advance()
    first = environment.received_mast_commands[-1]
    assert workflow.phase is WindowCleaningPhase.ACQUIRING_CONTACT
    workflow.advance()
    second = environment.received_mast_commands[-1]

    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert len(environment.received_mast_commands) == command_count + 2
    assert second.extension_m - first.extension_m == pytest.approx(0.005)


def test_cleaning_locks_normal_depth_at_first_measured_contact() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    workflow.contact_compression_provider = lambda: 0.010
    workflow.advance()
    acquired_extension_m = environment.received_mast_commands[-1].extension_m
    assert acquired_extension_m < 0.7

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.CLEANING
    workflow.advance()

    cleaning_command = environment.received_mast_commands[-1]
    assert cleaning_command.extension_m == pytest.approx(acquired_extension_m)


def test_contact_loss_during_cleaning_pauses_without_normal_push() -> None:
    workflow, environment = make_workflow()
    workflow.maximum_contact_recovery_attempts = 0
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    compression_m = 0.010
    workflow.contact_compression_provider = lambda: compression_m
    workflow.advance()
    workflow.advance()
    command_count = len(environment.received_mast_commands)
    compression_m = 0.001

    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.PAUSED
    assert len(environment.received_mast_commands) == command_count + 1
    assert environment.received_mast_commands[-1].extension_m < 0.7
    fault = next(
        event
        for event in reversed(workflow.runtime.event_log.events)
        if event.event_name is EventName.CLEANING_FAULT
    )
    assert fault.fields["fault_code"] == CleaningFaultCode.CONTACT_LOSS
    assert fault.fields["brush_compression_m"] == 0.001


def test_contact_loss_disables_water_and_reacquires_the_same_waypoint() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    compression_m = 0.010
    workflow.contact_compression_provider = lambda: compression_m
    workflow.advance()
    workflow.advance()
    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.CLEANING
    waypoint_index = workflow._waypoint_index  # noqa: SLF001 - recovery invariant

    compression_m = 0.001
    workflow.advance()
    lost_contact_command = environment.received_mast_commands[-1]
    assert workflow.phase is WindowCleaningPhase.DISABLING_WATER_FOR_CONTACT_RECOVERY
    assert environment.water_enabled is True
    assert workflow._waypoint_index == waypoint_index  # noqa: SLF001

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.RECOVERING_CONTACT
    assert environment.water_enabled is False

    compression_m = 0.010
    workflow.advance()
    recovery_command = environment.received_mast_commands[-1]
    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER
    assert recovery_command.extension_m > lost_contact_command.extension_m
    assert recovery_command.yaw_rad == pytest.approx(lost_contact_command.yaw_rad)
    assert recovery_command.elevation_rad == pytest.approx(
        lost_contact_command.elevation_rad
    )
    assert workflow._waypoint_index == waypoint_index  # noqa: SLF001

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.CLEANING
    assert environment.water_enabled is True


def test_excess_compression_disables_water_and_releases_normal_pressure() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    compression_m = 0.010
    workflow.contact_compression_provider = lambda: compression_m
    workflow.advance()
    workflow.advance()
    workflow.advance()

    # A soft-band excursion is confirmed on consecutive samples, so a single
    # high reading is not enough to pay for a recovery cycle.
    compression_m = 0.016
    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.CLEANING
    workflow.advance()
    excess_command = environment.received_mast_commands[-1]
    assert workflow.phase is WindowCleaningPhase.DISABLING_WATER_FOR_CONTACT_RECOVERY
    assert environment.water_enabled is True

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.RECOVERING_CONTACT
    assert environment.water_enabled is False

    # The release retreats the normal command in guarded steps and ends on the
    # measured compression, not on a fixed backoff pose. Let compression fall as
    # the command retreats, the way a real brush unloads, so the terminating
    # criterion is actually exercised.
    reset_command_count = len(environment.received_mast_commands)
    released_steps = 0

    def releasing_compression() -> float:
        return max(0.0, 0.016 - 0.005 * released_steps)

    workflow.contact_compression_provider = releasing_compression
    while workflow._contact_recovery_direction < 0:  # noqa: SLF001
        before = len(environment.received_mast_commands)
        workflow.advance()
        if len(environment.received_mast_commands) > before:
            released_steps += 1
    reset_commands = environment.received_mast_commands[reset_command_count:]
    assert workflow.phase is WindowCleaningPhase.RECOVERING_CONTACT
    assert reset_commands
    # Each retreat is one guarded step, so the release stays well inside the
    # four-step budget instead of chasing an absolute pose.
    assert workflow._contact_release_normal_steps == 0  # noqa: SLF001
    assert reset_commands[-1].extension_m < excess_command.extension_m

    compression_m = 0.010
    workflow.contact_compression_provider = lambda: compression_m
    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.ENABLING_WATER

    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.CLEANING
    assert environment.water_enabled is True


def test_contact_reset_resumes_all_top_passes_with_wider_transition_backoff() -> None:
    workflow, environment = make_workflow()
    assert workflow.target is not None
    workflow.window_provider = LinearWindowProvider(
        workflow.target,
        backoff_extension_m=0.45,
        contact_reset_extension_m=0.62,
    )

    def refresh_safety_inputs() -> None:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )

    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        refresh_safety_inputs()
        workflow.advance()

    force_excess_compression = False
    released_steps = 0

    def compression() -> float:
        if force_excess_compression:
            # Unload as the normal command retreats, so the release terminates
            # on measured compression the way the real brush does.
            return max(0.0, 0.016 - 0.005 * released_steps)
        return (
            0.010
            if environment.received_mast_commands[-1].extension_m >= 0.699
            else 0.0
        )

    workflow.clearance_gate = SafeMeasuredContactGate()
    workflow.contact_compression_provider = compression
    for _ in range(64):
        refresh_safety_inputs()
        workflow.advance()
        if workflow.phase is WindowCleaningPhase.CLEANING:
            break
    assert workflow.phase is WindowCleaningPhase.CLEANING

    force_excess_compression = True
    # One extra sample: a soft-band excursion is confirmed on consecutive
    # readings before a recovery cycle is paid for.
    refresh_safety_inputs()
    workflow.advance()
    refresh_safety_inputs()
    workflow.advance()
    refresh_safety_inputs()
    workflow.advance()
    assert workflow.phase is WindowCleaningPhase.RECOVERING_CONTACT

    reset_command_count = len(environment.received_mast_commands)
    for _ in range(workflow.maximum_contact_release_steps):
        refresh_safety_inputs()
        before = len(environment.received_mast_commands)
        workflow.advance()
        if len(environment.received_mast_commands) > before:
            released_steps += 1
        if workflow._contact_recovery_direction > 0:  # noqa: SLF001
            break

    reset_commands = environment.received_mast_commands[reset_command_count:]
    assert workflow.phase is WindowCleaningPhase.RECOVERING_CONTACT
    assert workflow._contact_recovery_direction > 0  # noqa: SLF001
    # The release ends when compression reaches the target, so it costs a few
    # guarded steps rather than a fixed retreat to an absolute backoff pose.
    assert reset_commands
    assert len(reset_commands) <= workflow.maximum_contact_release_normal_steps
    assert reset_commands[-1].extension_m < 0.699

    force_excess_compression = False
    assert workflow.plan is not None
    for _ in range(256):
        refresh_safety_inputs()
        workflow.advance()
        if workflow.confirmed_stroke_count == workflow.plan.top_sweep_count:
            break

    assert workflow.confirmed_stroke_count == workflow.plan.top_sweep_count == 5
    assert workflow.phase is WindowCleaningPhase.DISABLING_WATER
    assert workflow._current_stroke().phase is CleaningStrokePhase.UPPER_BOX  # noqa: SLF001
    final_top_stroke = workflow.plan.strokes[workflow.plan.top_sweep_count - 1]
    expected_endpoint = workflow.window_provider.contact_target_for(  # type: ignore[attr-defined]
        workflow.target,
        final_top_stroke.end,
    )
    final_top_command = environment.received_mast_commands[-1]
    assert final_top_stroke.end.x_m > final_top_stroke.start.x_m
    assert final_top_command.yaw_rad == pytest.approx(expected_endpoint.yaw_rad)
    assert final_top_command.elevation_rad == pytest.approx(
        expected_endpoint.elevation_rad
    )


def test_missing_compression_feedback_fails_closed_during_acquisition() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    workflow.clearance_gate = SafeMeasuredContactGate()
    workflow.contact_compression_provider = lambda: None
    command_count = len(environment.received_mast_commands)

    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.PAUSED
    assert len(environment.received_mast_commands) == command_count + 1
    fault = next(
        event
        for event in reversed(workflow.runtime.event_log.events)
        if event.event_name is EventName.CLEANING_FAULT
    )
    assert fault.fields["fault_code"] == CleaningFaultCode.MOTION_FEEDBACK_INVALID


def test_excessive_contact_compression_pauses_without_normal_correction() -> None:
    workflow, environment = make_workflow()
    while workflow.phase is not WindowCleaningPhase.ACQUIRING_CONTACT:
        current = workflow.runtime.safety_inputs
        assert current is not None
        workflow.runtime.update_safety_inputs(
            current.model_copy(update={"observed_at_s": workflow.runtime.clock.now_s})
        )
        workflow.advance()

    gate = ContactCorrectionClearanceGate()
    workflow.clearance_gate = gate
    workflow.contact_compression_provider = lambda: 0.030
    command_count = len(environment.received_mast_commands)

    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.PAUSED
    assert len(environment.received_mast_commands) == command_count + 1
    assert gate.correction_targets == []
    fault = next(
        event
        for event in workflow.runtime.event_log.events
        if event.event_name is EventName.CLEANING_FAULT
    )
    assert fault.fields["brush_compression_m"] == 0.030


def test_missing_measured_pose_pauses_before_water_is_enabled() -> None:
    workflow, environment = make_workflow()

    def acknowledge_without_measurement(
        command: MastPositionCommand,
    ) -> ActuatorCommandResult:
        return ActuatorCommandResult(
            command_sequence_id=command.sequence_id,
            completed_at_s=workflow.runtime.clock.now_s,
            command_type="mast_position",
        )

    environment.execute_mast = acknowledge_without_measurement  # type: ignore[method-assign]

    workflow.advance()
    workflow.advance()

    assert workflow.phase is WindowCleaningPhase.PAUSED
    assert environment.water_enabled is False
    assert environment.received_water_commands == []


def test_clearance_fault_flattens_coordinate_evidence_into_event_scalars() -> None:
    workflow, _ = make_workflow()
    assessment = MountedClearanceAssessment(
        parameter_revision="test-diagnostics",
        safe=False,
        reason=MountedClearanceReason.MAST_GEOMETRY_INCONSISTENT,
        uncertainty_inflation_m=0.08,
        target_head_position_m=(0.6, 0.1, 2.5),
        measured_head_position_m=(0.5, 0.2, 2.4),
        geometry_consistency_component="pivot",
        geometry_consistency_error_m=0.024,
    )

    workflow._pause_for_clearance(  # noqa: SLF001 - verifies event boundary
        CleaningFaultCode.SAFETY_GATE_REJECTED,
        assessment,
        "fallback",
        correction_attempt=1,
    )

    event = next(
        item
        for item in workflow.runtime.event_log.events
        if item.event_name is EventName.CLEANING_FAULT
    )
    assert event.fields["target_head_x_m"] == 0.6
    assert event.fields["measured_head_z_m"] == 2.4
    assert event.fields["geometry_consistency_component"] == "pivot"
    assert event.fields["geometry_consistency_error_m"] == 0.024
    assert "target_head_position_m" not in event.fields


def test_measured_coverage_is_measured_from_strokes_not_restated_from_the_plan() -> (
    None
):
    """The measured field must be able to disagree with the planned one.

    It previously returned `plan.planned_coverage_ratio` verbatim, so it read the
    same whether every stroke swept the glass or none did, and no test could tell
    the difference. Feed the planner's own measurement an empty stroke tuple: a
    real measurement collapses to zero, a restatement of the plan does not.
    """
    workflow, _ = make_workflow()
    assert workflow.plan is not None
    assert workflow.target is not None
    geometry = workflow.target.geometry

    measured_none = workflow.planner.measured_coverage_ratio(
        geometry, (), reachable_lower_y_m=workflow.reachable_lower_y_m
    )
    measured_all = workflow.planner.measured_coverage_ratio(
        geometry,
        workflow.plan.strokes,
        reachable_lower_y_m=workflow.reachable_lower_y_m,
    )

    assert measured_none == 0.0
    assert measured_all > 0.9
    assert measured_none != workflow.plan.planned_coverage_ratio
