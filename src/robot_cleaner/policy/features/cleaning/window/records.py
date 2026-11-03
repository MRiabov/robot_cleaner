"""What a whole-window run measured, per waypoint and per stroke.

Each result is the run's own measurement, not a restatement of the plan: a
waypoint names where the carrier actually stood, the gap it held, and the
effort it carried, and a stroke is credited only from those numbers
([cleaning data models](../../../../../../docs/policy/features/cleaning/data-models.md)).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.policy.features.cleaning.models import PanePoint
from robot_cleaner.policy.features.cleaning.window.models import (
    CleaningStroke,
    CleaningStrokePhase,
    CleaningStrokeRegion,
    CreditedSegment,
    CreditedStrokeSweep,
    WindowPaneCoverageBreakdown,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.simulation.models import ActuatorId

# How many uncredited strokes, from the frontier, an attempt may be inside.
REWARD_WINDOW_SIZE = 5


class StrokePredicate(StrEnum):
    """The five conditions a credited stroke meets."""

    CARRIED = "CARRIED"
    CONTINUOUS = "CONTINUOUS"
    ON_PLAN = "ON_PLAN"
    SEATED = "SEATED"
    COMPLETE = "COMPLETE"


class WaypointRefusal(StrEnum):
    """Why a waypoint was not held: the plan at that pose, or the channel."""

    OUTSIDE_JOINT_TRAVEL = "OUTSIDE_JOINT_TRAVEL"
    OUTSIDE_STROKE_ENVELOPE = "OUTSIDE_STROKE_ENVELOPE"
    MECHANISM_REJECTED = "MECHANISM_REJECTED"
    CARRIER_CLEARANCE_BOUND = "CARRIER_CLEARANCE_BOUND"
    WALL_RETURN_CONTACT = "WALL_RETURN_CONTACT"
    BRUSH_POSE_CHANNEL_UNAVAILABLE = "BRUSH_POSE_CHANNEL_UNAVAILABLE"


class ContactInputSource(StrEnum):
    CARRIER_CLEARANCE = "carrier_clearance"


class PaneSurfaceSource(StrEnum):
    DECLARED_JOB_SPECIFICATION = "declared_job_specification"
    RECONSTRUCTED_DEPTH = "reconstructed_depth"


class ToolPoseSource(StrEnum):
    SIMULATOR_CARRIER_ORACLE_TRUTH = "simulator_carrier_oracle_truth"
    HEAD_CAMERA = "head_camera"
    BRUSH_POSE_CHANNEL = "brush_pose_channel"


class MastJointPose(BaseModel):
    """One commanded mast pose."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    yaw_rad: float
    elevation_rad: float
    extension_m: float


class WindowWaypointResult(BaseModel):
    """What the executor measured at one waypoint of one stroke."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_index: Annotated[int, Field(ge=0)]
    waypoint_index: Annotated[int, Field(ge=0)]
    planned: PanePoint
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    commanded_pose: MastJointPose | None = Field(default=None)
    carrier_point: PanePoint | None = Field(default=None)
    carrier_gap_m: float | None = Field(default=None)
    held_compression_m: Annotated[float, Field(ge=0.0)] | None = Field(default=None)
    engaged_width_m: Annotated[float, Field(ge=0.0)] = Field(default=0.0)
    in_plane_error_m: Annotated[float, Field(ge=0.0)] | None = Field(default=None)
    engaged_tip_count: Annotated[int, Field(ge=0)] = Field(default=0)
    tuft_compression_m: Annotated[float, Field(ge=0.0)] | None = Field(default=None)
    effort_residual: dict[ActuatorId, float] = Field(default_factory=dict)
    head_speed_m_s: Annotated[float, Field(ge=0.0)] | None = Field(default=None)
    wall_return_contacts: tuple[str, ...] = Field(default=())
    pose_channel_state: ChannelState | None = Field(default=None)
    measured_deflection_m: Annotated[float, Field(ge=0.0)] | None = Field(default=None)
    accepted: bool
    refusal: WaypointRefusal | None = Field(default=None)


class StrokeCreditRule(BaseModel):
    """The thresholds the five predicates read a stroke's waypoints against."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_compression_m: Annotated[float, Field(gt=0.0, lt=0.1)] = Field(
        default=0.002
    )
    maximum_compression_m: Annotated[float, Field(gt=0.0, lt=0.1)] = Field(
        default=0.020
    )
    # How far a carrier point may sit from its planned point and still be the
    # planned stroke. Provisional: the owner deferred the claim tolerance, so
    # this is the executor's own tracking bound, not an acceptance number.
    credit_margin_m: Annotated[float, Field(gt=0.0, lt=0.5)] = Field(default=0.020)
    # The elevation effort a seated head carries above its free-space baseline.
    # A few tufts at the design compression push back by a few newtons on a
    # boom metres long, so a real seat is several newton-metres; less is the
    # baseline's own pose difference.
    seated_effort_residual_n_m: Annotated[float, Field(gt=0.0, lt=1000.0)] = Field(
        default=2.0
    )
    settled_head_speed_m_s: Annotated[float, Field(gt=0.0, lt=1.0)] = Field(
        default=0.02
    )

    def holds_compression(self, waypoint: WindowWaypointResult) -> bool:
        return (
            waypoint.held_compression_m is not None
            and self.minimum_compression_m
            <= waypoint.held_compression_m
            <= self.maximum_compression_m
        )

    def failed_predicates(
        self, waypoints: Sequence[WindowWaypointResult]
    ) -> tuple[StrokePredicate, ...]:
        """Return the predicates a stroke's waypoints do not meet."""
        accepted = [waypoint for waypoint in waypoints if waypoint.accepted]
        failed: list[StrokePredicate] = []
        if not accepted or not all(
            self.holds_compression(waypoint) and waypoint.engaged_tip_count > 0
            for waypoint in accepted
        ):
            failed.append(StrokePredicate.CARRIED)
        if not waypoints or not all(waypoint.accepted for waypoint in waypoints):
            failed.append(StrokePredicate.CONTINUOUS)
        if not accepted or not all(
            waypoint.in_plane_error_m is not None
            and waypoint.in_plane_error_m <= self.credit_margin_m
            for waypoint in accepted
        ):
            failed.append(StrokePredicate.ON_PLAN)
        if not accepted or not all(self._seated(waypoint) for waypoint in accepted):
            failed.append(StrokePredicate.SEATED)
        if not waypoints or not waypoints[-1].accepted:
            failed.append(StrokePredicate.COMPLETE)
        return tuple(failed)

    def credited_segments(
        self, waypoints: Sequence[WindowWaypointResult]
    ) -> tuple[CreditedSegment, ...]:
        """Join consecutive accepted waypoints that held the compression range.

        Only neighbours in the stroke's own waypoint order are joined, so a
        refused waypoint between two accepted ones breaks the segment, and an
        isolated waypoint has none.
        """
        segments: list[CreditedSegment] = []
        for start, end in zip(waypoints, waypoints[1:], strict=False):
            if not (
                start.accepted
                and end.accepted
                and self.holds_compression(start)
                and self.holds_compression(end)
                and start.carrier_point is not None
                and end.carrier_point is not None
            ):
                continue
            segments.append(
                CreditedSegment(
                    start=start.carrier_point,
                    end=end.carrier_point,
                    engaged_width_m=min(start.engaged_width_m, end.engaged_width_m),
                )
            )
        return tuple(segments)

    def _seated(self, waypoint: WindowWaypointResult) -> bool:
        residual = waypoint.effort_residual.get(ActuatorId.MAST_ELEVATION)
        return (
            residual is not None
            and abs(residual) >= self.seated_effort_residual_n_m
            and waypoint.head_speed_m_s is not None
            and waypoint.head_speed_m_s <= self.settled_head_speed_m_s
        )


class WindowStrokeResult(BaseModel):
    """One attempted stroke, judged on its own waypoints."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_index: Annotated[int, Field(ge=0)]
    phase: CleaningStrokePhase
    contact_region: CleaningStrokeRegion
    waypoints: tuple[WindowWaypointResult, ...]
    attempted_waypoint_count: Annotated[int, Field(ge=0)]
    accepted_waypoint_count: Annotated[int, Field(ge=0)]
    contact_waypoint_count: Annotated[int, Field(ge=0)]
    minimum_held_compression_m: float | None = Field(default=None)
    maximum_held_compression_m: float | None = Field(default=None)
    first_refused_waypoint_index: Annotated[int, Field(ge=0)] | None = Field(
        default=None
    )
    failed_predicates: tuple[StrokePredicate, ...] = Field(default=())
    credited: bool
    credited_pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    segments: tuple[CreditedSegment, ...] = Field(default=())

    @classmethod
    def judge(
        cls,
        stroke: CleaningStroke,
        waypoints: Sequence[WindowWaypointResult],
        rule: StrokeCreditRule,
        credit_ratio: float,
        segments: tuple[CreditedSegment, ...],
    ) -> WindowStrokeResult:
        accepted = [waypoint for waypoint in waypoints if waypoint.accepted]
        held = [
            waypoint.held_compression_m
            for waypoint in accepted
            if waypoint.held_compression_m is not None
        ]
        failed = rule.failed_predicates(waypoints)
        return cls(
            stroke_index=stroke.stroke_index,
            phase=stroke.phase,
            contact_region=stroke.contact_region,
            waypoints=tuple(waypoints),
            attempted_waypoint_count=len(waypoints),
            accepted_waypoint_count=len(accepted),
            contact_waypoint_count=sum(
                1 for waypoint in accepted if waypoint.engaged_tip_count > 0
            ),
            minimum_held_compression_m=min(held, default=None),
            maximum_held_compression_m=max(held, default=None),
            first_refused_waypoint_index=next(
                (
                    waypoint.waypoint_index
                    for waypoint in waypoints
                    if waypoint.refusal is not None
                ),
                None,
            ),
            failed_predicates=failed,
            credited=not failed,
            credited_pane_coverage_ratio=credit_ratio,
            segments=segments,
        )

    def sweep(self, stroke: CleaningStroke) -> CreditedStrokeSweep:
        return CreditedStrokeSweep(stroke=stroke, segments=self.segments)


class StrokeAttempt(BaseModel):
    """One attempt at one planned stroke and whether it was credited."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stroke_index: Annotated[int, Field(ge=0)]
    credited: bool


def next_uncredited_strokes(
    stroke_indices: Iterable[int],
    credited: Collection[int],
    window_size: int = REWARD_WINDOW_SIZE,
) -> tuple[int, ...]:
    """Return the reward window: the first uncredited strokes in plan order.

    `stroke_indices` is the plan's own order. The frontier is the lowest stroke
    not yet credited, so an untouched hole stays inside the window however many
    strokes after it were credited.
    """
    window: list[int] = []
    for index in stroke_indices:
        if index in credited:
            continue
        window.append(index)
        if len(window) == window_size:
            break
    return tuple(window)


def reward_sequence(
    attempts: Sequence[StrokeAttempt], window_size: int = REWARD_WINDOW_SIZE
) -> tuple[int, ...]:
    """Score each attempt against the window of the next uncredited strokes.

    An attempt earns `1` when its stroke was uncredited, inside the first
    `window_size` uncredited strokes from the frontier, and credited. Only an
    earned attempt credits its stroke, so an untouched hole at the frontier
    pins the window and caps how far a run can get.
    """
    credited: set[int] = set()
    rewards: list[int] = []
    for attempt in attempts:
        window = next_uncredited_strokes(
            range(max(credited | {attempt.stroke_index}) + 1), credited, window_size
        )
        earned = attempt.credited and attempt.stroke_index in window
        if earned:
            credited.add(attempt.stroke_index)
        rewards.append(1 if earned else 0)
    return tuple(rewards)


class FrameRegionOutcome(BaseModel):
    """What one run did to one derived frame region."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    region_id: Annotated[str, Field(min_length=1)]
    contact_region: CleaningStrokeRegion
    planned_strokes: Annotated[int, Field(ge=0)]
    credited_strokes: Annotated[int, Field(ge=0)]
    swept_fraction: Annotated[float, Field(ge=0.0, le=1.0)]
    complete: bool


class WindowCleaningResult(BaseModel):
    """What one whole-window run actually swept."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    window_id: Annotated[str, Field(min_length=1)]
    executed_strokes: Annotated[int, Field(ge=0)]
    ticks: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    wall_time_s: Annotated[float, Field(ge=0.0)]
    strokes: tuple[WindowStrokeResult, ...]
    reward_sequence: tuple[int, ...]
    pane_coverage_ratio: Annotated[float, Field(ge=0.0, le=1.0)]
    breakdown: WindowPaneCoverageBreakdown
    frame_regions: tuple[FrameRegionOutcome, ...] = Field(default=())
    frame_pass_complete: bool = True
    maximum_compression_m: Annotated[float, Field(ge=0.0)]
    mean_compression_m: Annotated[float, Field(ge=0.0)]
    contact_sample_count: Annotated[int, Field(ge=0)]
    maximum_base_speed_m_s: Annotated[float, Field(ge=0.0)]
    minimum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    maximum_measured_support_load_n: Annotated[float, Field(ge=0.0)]
    support_input_source: str = Field(
        default="declared_support_oracle_truth", min_length=1
    )
    contact_input_source: ContactInputSource = Field(
        default=ContactInputSource.CARRIER_CLEARANCE
    )
    pane_surface_source: PaneSurfaceSource = Field(
        default=PaneSurfaceSource.DECLARED_JOB_SPECIFICATION
    )
    tool_pose_source: ToolPoseSource = Field(
        default=ToolPoseSource.SIMULATOR_CARRIER_ORACLE_TRUTH
    )
