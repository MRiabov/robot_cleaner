"""Repeatable, simulator-neutral job site edge navigation policy."""

from collections.abc import Callable
from dataclasses import dataclass, field
from math import hypot
from typing import Protocol

from robot_cleaner.policy.features.navigation.models import (
    JobSiteGeometry,
    LocalizationEstimate,
    NavigationAuthorization,
    NavigationPolicyConfiguration,
    NavigationRejectionReason,
    Trajectory2D,
    WindowApproachPose,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    ActuatorCommandAuthority,
    DriveVelocityActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    WorkflowState,
)
from robot_cleaner.runtime.models import EventName, EventValue
from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D


class NavigationClock(Protocol):
    """Expose policy time without coupling navigation to a runtime implementation."""

    @property
    def now_s(self) -> float: ...


class NavigationEventSink(Protocol):
    """Accept structured navigation events, as the runtime event log does."""

    def emit(
        self,
        event_name: EventName,
        simulation_time_s: float,
        fields: dict[str, EventValue],
    ) -> object: ...


class SequenceAuthority(Protocol):
    """Expose the last accepted actuator command sequence for monotonic actuator command issuance."""

    last_accepted_sequence_id: int


class NavigationRuntimePort(Protocol):
    """Minimal runtime interface needed by the navigation workflow.

    The interface members are read-only properties, so a runtime whose attributes have
    narrower concrete types still satisfies the port.
    """

    @property
    def clock(self) -> NavigationClock: ...

    @property
    def event_log(self) -> NavigationEventSink: ...

    @property
    def safety_gate(self) -> SequenceAuthority: ...

    @property
    def workflow_state(self) -> WorkflowState: ...

    @property
    def active_authority(self) -> ActuatorCommandAuthority: ...

    def execute_drive(
        self, actuator_command: DriveVelocityActuatorCommand
    ) -> object: ...

    def pause(
        self, authority: ActuatorCommandAuthority = ActuatorCommandAuthority.LOCAL
    ) -> None: ...


class JobSiteGeometrySource(Protocol):
    """Supplies job site geometry without exposing simulator implementation."""

    def job_site_geometry(self) -> JobSiteGeometry:
        """Return the current bounded operating region and prohibited regions."""
        ...


class NavigationMotionExecutor(Protocol):
    """Move an authorized route and return measured simulator-neutral localization."""

    def move_to(
        self,
        *,
        runtime: NavigationRuntimePort,
        localization: LocalizationEstimate,
        target: WindowApproachPose,
        job_site: JobSiteGeometry,
        gate: "FixedRuleNavigationGate",
        authority: ActuatorCommandAuthority,
        next_sequence_id: Callable[[], int],
    ) -> LocalizationEstimate | None: ...


@dataclass(frozen=True)
class OracleTruthJobSiteGeometrySource:
    """Fixed ground-truth job site geometry used before the estimated map exists."""

    geometry: JobSiteGeometry

    def job_site_geometry(self) -> JobSiteGeometry:
        """Return the exact scenario geometry without a simulator dependency."""
        return self.geometry


@dataclass(frozen=True)
class FixedRuleNavigationGate:
    """Validator that refuses with a reason for every autonomous or remote-assisted trajectory."""

    policy_configuration: NavigationPolicyConfiguration = field(
        default_factory=NavigationPolicyConfiguration
    )

    def authorize(
        self,
        *,
        trajectory: Trajectory2D,
        target: WindowApproachPose,
        job_site: JobSiteGeometry,
        localization: LocalizationEstimate,
        simulation_time_s: float,
    ) -> NavigationAuthorization:
        """Validate geometry, confidence, freshness, buffer, and approach consistency."""
        input_reason = self._input_reason(job_site, localization, simulation_time_s)
        if input_reason is not None:
            return _rejected(input_reason)
        if (
            localization.frame_id != job_site.frame_id
            or target.frame_id != job_site.frame_id
        ):
            return _rejected(NavigationRejectionReason.FRAME_MISMATCH)
        if trajectory.points[0] != localization.position:
            return _rejected(NavigationRejectionReason.TRAJECTORY_START_MISMATCH)
        if trajectory.points[-1] != target.position:
            return _rejected(NavigationRejectionReason.TARGET_MISMATCH)

        point_reason = self._point_reason(
            trajectory.points[0],
            job_site,
            NavigationRejectionReason.START_OUTSIDE_STAY_REGION,
        )
        if point_reason is not None:
            return _rejected(point_reason)
        point_reason = self._point_reason(
            trajectory.points[-1],
            job_site,
            NavigationRejectionReason.TARGET_OUTSIDE_STAY_REGION,
        )
        if point_reason is not None:
            return _rejected(point_reason)
        for start, end in zip(trajectory.points, trajectory.points[1:]):
            segment_reason = self._segment_reason(start, end, job_site)
            if segment_reason is not None:
                return _rejected(segment_reason)
        return NavigationAuthorization(authorized=True)

    def _input_reason(
        self,
        job_site: JobSiteGeometry,
        localization: LocalizationEstimate,
        simulation_time_s: float,
    ) -> NavigationRejectionReason | None:
        if (
            job_site.semantic_confidence
            < self.policy_configuration.minimum_semantic_confidence
        ):
            return NavigationRejectionReason.SEMANTIC_CONFIDENCE_LOW
        if _age_is_invalid(
            simulation_time_s,
            job_site.observed_at_s,
            self.policy_configuration.maximum_semantic_age_s,
        ):
            return NavigationRejectionReason.SEMANTIC_GEOMETRY_STALE
        if (
            localization.confidence
            < self.policy_configuration.minimum_localization_confidence
        ):
            return NavigationRejectionReason.LOCALIZATION_CONFIDENCE_LOW
        if _age_is_invalid(
            simulation_time_s,
            localization.observed_at_s,
            self.policy_configuration.maximum_localization_age_s,
        ):
            return NavigationRejectionReason.LOCALIZATION_STALE
        return None

    def _point_reason(
        self,
        point: Point2D,
        job_site: JobSiteGeometry,
        outside_reason: NavigationRejectionReason,
    ) -> NavigationRejectionReason | None:
        if not _point_in_polygon(point, job_site.stay_region):
            return outside_reason
        if (
            _point_to_polygon_edge_distance(point, job_site.stay_region)
            <= self.policy_configuration.job_site_edge_buffer_m
        ):
            return NavigationRejectionReason.JOB_SITE_EDGE_BUFFER
        for no_go in job_site.no_go_regions:
            if _point_in_polygon(point, no_go):
                return NavigationRejectionReason.NO_GO_REGION
            if (
                _point_to_polygon_edge_distance(point, no_go)
                <= self.policy_configuration.job_site_edge_buffer_m
            ):
                return NavigationRejectionReason.NO_GO_BUFFER
        return None

    def _segment_reason(
        self, start: Point2D, end: Point2D, job_site: JobSiteGeometry
    ) -> NavigationRejectionReason | None:
        if _segment_intersects_polygon_edge(start, end, job_site.stay_region):
            return NavigationRejectionReason.TRAJECTORY_LEAVES_STAY_REGION
        if (
            _segment_to_polygon_edge_distance(start, end, job_site.stay_region)
            <= self.policy_configuration.job_site_edge_buffer_m
        ):
            return NavigationRejectionReason.JOB_SITE_EDGE_BUFFER
        for no_go in job_site.no_go_regions:
            if _segment_intersects_polygon_edge(start, end, no_go):
                return NavigationRejectionReason.NO_GO_REGION
            if (
                _segment_to_polygon_edge_distance(start, end, no_go)
                <= self.policy_configuration.job_site_edge_buffer_m
            ):
                return NavigationRejectionReason.NO_GO_BUFFER
        return None


@dataclass
class JobSiteNavigationWorkflow:
    """Drive only gate-authorized approach trajectories and retain visited targets."""

    runtime: NavigationRuntimePort
    job_site_geometry_source: JobSiteGeometrySource
    gate: FixedRuleNavigationGate
    localization: LocalizationEstimate
    motion_executor: NavigationMotionExecutor | None = None
    visited_windows: list[str] = field(default_factory=list)
    last_decision: NavigationAuthorization | None = None

    def navigate_to(
        self,
        target: WindowApproachPose,
        authority: ActuatorCommandAuthority = ActuatorCommandAuthority.AUTONOMY,
    ) -> bool:
        """Validate a direct conservative segment, drive it, stop, and emit the arrival event."""
        job_site = self.job_site_geometry_source.job_site_geometry()
        trajectory = Trajectory2D(points=(self.localization.position, target.position))
        decision = self.gate.authorize(
            trajectory=trajectory,
            target=target,
            job_site=job_site,
            localization=self.localization,
            simulation_time_s=self.runtime.clock.now_s,
        )
        self.last_decision = decision
        self._emit_decision(target, decision, job_site)
        if not decision.authorized:
            self._stop_and_pause(decision.reason, authority)
            return False

        if self.motion_executor is not None:
            measured = self.motion_executor.move_to(
                runtime=self.runtime,
                localization=self.localization,
                target=target,
                job_site=job_site,
                gate=self.gate,
                authority=authority,
                next_sequence_id=self._next_sequence_id,
            )
            if measured is None:
                self.last_decision = _rejected(
                    NavigationRejectionReason.RUNTIME_ACTUATOR_COMMAND_REJECTED
                )
                self._emit_decision(target, self.last_decision, job_site)
                self._stop_and_pause(self.last_decision.reason, authority)
                return False
            self.localization = measured
        elif not self._execute_acknowledged_drive(target, authority, job_site):
            return False
        self.visited_windows.append(target.window_id)
        self.runtime.event_log.emit(
            EventName.NAVIGATION_ARRIVED,
            self.runtime.clock.now_s,
            {
                "window_id": target.window_id,
                "geometry_revision": job_site.geometry_revision,
            },
        )
        return True

    def _execute_acknowledged_drive(
        self,
        target: WindowApproachPose,
        authority: ActuatorCommandAuthority,
        job_site: JobSiteGeometry,
    ) -> bool:
        drive_result = self.runtime.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=self._next_sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=authority,
                linear_velocity_mps=self.gate.policy_configuration.maximum_linear_velocity_mps,
                angular_velocity_radps=0.0,
            )
        )
        if isinstance(drive_result, CommandRejectionReason):
            self.last_decision = _rejected(
                NavigationRejectionReason.RUNTIME_ACTUATOR_COMMAND_REJECTED
            )
            self._emit_decision(target, self.last_decision, job_site)
            self._stop_and_pause(self.last_decision.reason, authority)
            return False
        stop_result = self.runtime.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=self._next_sequence_id(),
                issued_at_s=self.runtime.clock.now_s,
                authority=authority,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        if isinstance(stop_result, CommandRejectionReason):
            self.last_decision = _rejected(
                NavigationRejectionReason.RUNTIME_ACTUATOR_COMMAND_REJECTED
            )
            self._emit_decision(target, self.last_decision, job_site)
            self._stop_and_pause(self.last_decision.reason, authority)
            return False
        self.localization = self.localization.model_copy(
            update={
                "position": target.position,
                "observed_at_s": self.runtime.clock.now_s,
            }
        )
        return True

    def navigate_to_safe_job_completion_pose(
        self, authority: ActuatorCommandAuthority = ActuatorCommandAuthority.AUTONOMY
    ) -> bool:
        """End an autonomous job only at the validated in-region job completion pose."""
        return self.navigate_to(
            WindowApproachPose(
                window_id="job-completion",
                position=self.job_site_geometry_source.job_site_geometry().safe_job_completion_pose,
            ),
            authority,
        )

    def stop_for_fault_or_connectivity_loss(
        self,
        reason: str,
        authority: ActuatorCommandAuthority = ActuatorCommandAuthority.AUTONOMY,
    ) -> None:
        """Stop in place; faults never induce an autonomous exit trajectory."""
        self._stop_and_pause(reason, authority)

    def _stop_and_pause(
        self,
        reason: NavigationRejectionReason | str | None,
        authority: ActuatorCommandAuthority,
    ) -> None:
        if self.runtime.workflow_state in {
            WorkflowState.MANUAL,
            WorkflowState.ASSISTED,
            WorkflowState.READY_TO_CLEAN,
            WorkflowState.CLEANING,
        }:
            stop_authority = (
                authority
                if authority is ActuatorCommandAuthority.LOCAL
                or authority is self.runtime.active_authority
                else ActuatorCommandAuthority.LOCAL
            )
            self.runtime.pause(stop_authority)
        self.runtime.event_log.emit(
            EventName.NAVIGATION_STOP,
            self.runtime.clock.now_s,
            {"reason": str(reason or "STOP_REQUESTED"), "authority": authority},
        )

    def _emit_decision(
        self,
        target: WindowApproachPose,
        decision: NavigationAuthorization,
        job_site: JobSiteGeometry,
    ) -> None:
        self.runtime.event_log.emit(
            EventName.NAVIGATION_DECISION,
            self.runtime.clock.now_s,
            {
                "window_id": target.window_id,
                "geometry_revision": job_site.geometry_revision,
                "authorized": decision.authorized,
                "reason": decision.reason.value if decision.reason is not None else "",
            },
        )

    def _next_sequence_id(self) -> int:
        return self.runtime.safety_gate.last_accepted_sequence_id + 1


def _rejected(reason: NavigationRejectionReason) -> NavigationAuthorization:
    return NavigationAuthorization(authorized=False, reason=reason)


def _age_is_invalid(now_s: float, observed_at_s: float, maximum_age_s: float) -> bool:
    age_s = now_s - observed_at_s
    return age_s < 0.0 or age_s > maximum_age_s


def _point_in_polygon(point: Point2D, polygon: Polygon2D) -> bool:
    if _point_to_polygon_edge_distance(point, polygon) <= 1.0e-9:
        return True
    inside = False
    vertices = polygon.vertices
    for start, end in zip(vertices, vertices[1:] + vertices[:1], strict=True):
        crosses = (start.y_m > point.y_m) != (end.y_m > point.y_m)
        if crosses:
            crossing_x = (end.x_m - start.x_m) * (point.y_m - start.y_m) / (
                end.y_m - start.y_m
            ) + start.x_m
            if point.x_m < crossing_x:
                inside = not inside
    return inside


def _point_to_polygon_edge_distance(point: Point2D, polygon: Polygon2D) -> float:
    return min(
        _point_to_segment_distance(point, start, end)
        for start, end in _polygon_edges(polygon)
    )


def _segment_intersects_polygon_edge(
    start: Point2D, end: Point2D, polygon: Polygon2D
) -> bool:
    return any(
        _segments_intersect_or_touch(start, end, edge_start, edge_end)
        for edge_start, edge_end in _polygon_edges(polygon)
    )


def _segment_to_polygon_edge_distance(
    start: Point2D, end: Point2D, polygon: Polygon2D
) -> float:
    return min(
        _segment_to_segment_distance(start, end, edge_start, edge_end)
        for edge_start, edge_end in _polygon_edges(polygon)
    )


def _polygon_edges(polygon: Polygon2D) -> tuple[tuple[Point2D, Point2D], ...]:
    vertices = polygon.vertices
    return tuple(
        (vertices[index], vertices[(index + 1) % len(vertices)])
        for index in range(len(vertices))
    )


def _point_to_segment_distance(point: Point2D, start: Point2D, end: Point2D) -> float:
    delta_x = end.x_m - start.x_m
    delta_y = end.y_m - start.y_m
    length_squared = delta_x * delta_x + delta_y * delta_y
    projection = (
        (point.x_m - start.x_m) * delta_x + (point.y_m - start.y_m) * delta_y
    ) / length_squared
    ratio = min(1.0, max(0.0, projection))
    return hypot(
        point.x_m - (start.x_m + ratio * delta_x),
        point.y_m - (start.y_m + ratio * delta_y),
    )


def _segment_to_segment_distance(
    first_start: Point2D, first_end: Point2D, second_start: Point2D, second_end: Point2D
) -> float:
    if _segments_intersect_or_touch(first_start, first_end, second_start, second_end):
        return 0.0
    return min(
        _point_to_segment_distance(first_start, second_start, second_end),
        _point_to_segment_distance(first_end, second_start, second_end),
        _point_to_segment_distance(second_start, first_start, first_end),
        _point_to_segment_distance(second_end, first_start, first_end),
    )


def _segments_intersect_or_touch(
    first_start: Point2D,
    first_end: Point2D,
    second_start: Point2D,
    second_end: Point2D,
) -> bool:
    def orientation(origin: Point2D, first: Point2D, second: Point2D) -> float:
        return (first.x_m - origin.x_m) * (second.y_m - origin.y_m) - (
            first.y_m - origin.y_m
        ) * (second.x_m - origin.x_m)

    def on_segment(origin: Point2D, point: Point2D, end: Point2D) -> bool:
        return min(origin.x_m, end.x_m) <= point.x_m <= max(
            origin.x_m, end.x_m
        ) and min(origin.y_m, end.y_m) <= point.y_m <= max(origin.y_m, end.y_m)

    first = orientation(first_start, first_end, second_start)
    second = orientation(first_start, first_end, second_end)
    third = orientation(second_start, second_end, first_start)
    fourth = orientation(second_start, second_end, first_end)
    if first * second < 0.0 and third * fourth < 0.0:
        return True
    return (
        (abs(first) <= 1.0e-9 and on_segment(first_start, second_start, first_end))
        or (abs(second) <= 1.0e-9 and on_segment(first_start, second_end, first_end))
        or (abs(third) <= 1.0e-9 and on_segment(second_start, first_start, second_end))
        or (abs(fourth) <= 1.0e-9 and on_segment(second_start, first_end, second_end))
    )
