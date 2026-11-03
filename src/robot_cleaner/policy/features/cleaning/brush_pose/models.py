"""Typed contracts for the optical brush-pose channel.

One camera and two marker groups produce one estimate: the mast's shape from the
markers at the telescopic section exits, and the carrier's position from the
constellation on the head. The head orientation is an input from its inertial
unit, not a camera measurement. Every field here is either a measured value, the
calibration that turns a centroid into one, or the bound the estimate is refused
against ([brush pose](../../../../../../docs/hardware/brush-pose.md)).
"""

from enum import StrEnum
from math import isfinite
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)

Vector3 = tuple[float, float, float]
QuaternionWxyz = tuple[float, float, float, float]


def _dot(first: Vector3, second: Vector3) -> float:
    return sum(a * b for a, b in zip(first, second, strict=True))


def _cross(first: Vector3, second: Vector3) -> Vector3:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


class BrushPoseRefusalReason(StrEnum):
    """Why an estimate is not usable, named rather than averaged away."""

    MISSING_MARKER = "MISSING_MARKER"
    MARKER_IDENTITY_MISMATCH = "MARKER_IDENTITY_MISMATCH"
    STALE_MEASUREMENT = "STALE_MEASUREMENT"
    OVER_BOUND = "OVER_BOUND"
    UNDER_CONSTRAINED = "UNDER_CONSTRAINED"
    DEGENERATE_GEOMETRY = "DEGENERATE_GEOMETRY"
    INVALID_CAPTURE = "INVALID_CAPTURE"


class BrushPoseSource(StrEnum):
    """What contributed to one estimate."""

    SECTION_MARKERS = "SECTION_MARKERS"
    CARRIER_CONSTELLATION = "CARRIER_CONSTELLATION"
    JOINT_FEEDBACK = "JOINT_FEEDBACK"
    HEAD_INERTIAL = "HEAD_INERTIAL"


class SectionMarkerSpec(BaseModel):
    """One marker at a telescopic section exit, identified by its blink rate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    marker_id: str = Field(min_length=1, max_length=32)
    modulation_hz: Annotated[float, Field(gt=0.0, lt=1000.0)]
    station_index: Annotated[int, Field(ge=0, le=15)]
    # The marker's nominal position relative to the station point, in the
    # section frame. The estimator subtracts it, so the reported offset is the
    # bend and not the mount.
    mount_offset_station_m: Vector3 = (0.0, 0.0, 0.0)


class CarrierMarkerSpec(BaseModel):
    """One marker of the rigid constellation on the head, in the head frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    marker_id: str = Field(min_length=1, max_length=32)
    modulation_hz: Annotated[float, Field(gt=0.0, lt=1000.0)]
    head_position_m: Vector3


class BrushPoseCameraIntrinsics(BaseModel):
    """The calibrated lens a centroid is read through."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    width_px: Annotated[int, Field(gt=0)]
    height_px: Annotated[int, Field(gt=0)]
    focal_length_px: tuple[float, float]
    principal_point_px: tuple[float, float]
    # A centroid's precision in pixels. It is the distance one centroid can move
    # a marker's reported position, and it is a property of the detector, the
    # exposure, and how many pixels the spot covers, not of the lens's
    # resolution. `1.0 px` is the conservative design case; `0.1 px` is a
    # stretch a higher-resolution or deliberately defocused spot has to earn
    # ([brush pose](../../../../../../docs/hardware/brush-pose.md#what-the-chain-assumes)).
    centroid_pixel_fraction: Annotated[float, Field(gt=0.0, le=1.0)] = 1.0

    @model_validator(mode="after")
    def require_a_usable_lens(self) -> "BrushPoseCameraIntrinsics":
        if any(value <= 0.0 or not isfinite(value) for value in self.focal_length_px):
            raise ValueError("BRUSH_POSE_FOCAL_LENGTH_INVALID")
        if not all(isfinite(value) for value in self.principal_point_px):
            raise ValueError("BRUSH_POSE_PRINCIPAL_POINT_INVALID")
        return self


class BrushPoseRig(BaseModel):
    """The calibrated camera and marker arrangement one machine carries."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str = Field(min_length=1, max_length=64)
    intrinsics: BrushPoseCameraIntrinsics
    section_markers: tuple[SectionMarkerSpec, ...] = Field(min_length=1)
    carrier_markers: tuple[CarrierMarkerSpec, ...] = Field(min_length=3)
    # The elevation the camera is held at while the mast operates, in the robot
    # frame. It is the preferred view; the camera's measured direction replaces
    # it once the pointing mount exists.
    home_yaw_rad: float = 0.0
    home_pitch_rad: float = 0.0

    @model_validator(mode="after")
    def require_unique_markers(self) -> "BrushPoseRig":
        markers = (*self.section_markers, *self.carrier_markers)
        if len({marker.marker_id for marker in markers}) != len(markers):
            raise ValueError("BRUSH_POSE_MARKER_ID_DUPLICATE")
        if len({marker.modulation_hz for marker in markers}) != len(markers):
            raise ValueError("BRUSH_POSE_MODULATION_DUPLICATE")
        if len(self.carrier_markers) < 3:
            raise ValueError("BRUSH_POSE_CONSTELLATION_UNDER_CONSTRAINED")
        return self


class BrushPoseTiming(BaseModel):
    """How old a sample is when the consumer reads it."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    # The camera's exposure cadence. The simulator holds an estimate for this
    # long, so the channel is exercised at the rate the contract names rather
    # than at the control tick.
    update_rate_hz: Annotated[float, Field(gt=0.0)] = 30.0
    # Exposure, readout, transfer, and detection, stamped at mid-exposure.
    capture_latency_s: Annotated[float, Field(ge=0.0)] = 0.05

    @property
    def update_period_s(self) -> float:
        return 1.0 / self.update_rate_hz


class BrushPoseContract(BaseModel):
    """The bounds the estimate is refused against.

    The position bound is the gap the contact bound spends; the orientation
    bound is how accurately the inertial units must supply the camera-to-head
    rotation for the translation solve, not a camera-derived attitude. The age
    is the freshness bound. The stopping distance and fault-detection time are
    safety numbers re-verified at P2 and are not read here
    ([brush pose](../../../../../../docs/hardware/brush-pose.md#what-the-channel-must-hold)).
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    position_error_bound_m: Annotated[float, Field(gt=0.0)] = 0.005
    orientation_error_bound_deg: Annotated[float, Field(gt=0.0)] = 0.5
    measurement_age_s: Annotated[float, Field(gt=0.0)] = 0.1
    maximum_deflection_m: Annotated[float, Field(gt=0.0)] = 0.35


class MastReference(BaseModel):
    """Where the rigid kinematics says the mast is, from joint feedback.

    The reference is the frame the optical measurement is compared against. The
    station planes are normal to the mast's `axis_robot`, and a section marker's
    mount offset is expressed in `station_frame_robot`; the estimator subtracts
    both, so a marker's ray yields the bend at its station.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    pivot_robot_m: Vector3
    # The nominal mast frame in the robot frame: columns are the section's
    # local `x`, `y`, and `z` (the axis).
    station_frame_robot: tuple[Vector3, Vector3, Vector3]
    station_axial_m: tuple[float, ...] = Field(min_length=3)
    tip_axial_m: Annotated[float, Field(ge=0.0)]

    @property
    def axis_robot(self) -> Vector3:
        return self.station_frame_robot[2]

    @model_validator(mode="after")
    def require_a_usable_reference(self) -> "MastReference":
        if any(
            not isfinite(value)
            for value in (
                *self.pivot_robot_m,
                *(v for c in self.station_frame_robot for v in c),
            )
        ):
            raise ValueError("BRUSH_POSE_REFERENCE_NOT_FINITE")
        columns = self.station_frame_robot
        for column in columns:
            if abs(_dot(column, column) - 1.0) > 1.0e-6:
                raise ValueError("BRUSH_POSE_REFERENCE_FRAME_NOT_UNIT")
        if (
            abs(_dot(columns[0], columns[1])) > 1.0e-6
            or abs(_dot(columns[0], columns[2])) > 1.0e-6
            or abs(_dot(columns[1], columns[2])) > 1.0e-6
        ):
            raise ValueError("BRUSH_POSE_REFERENCE_FRAME_NOT_ORTHOGONAL")
        if _dot(_cross(columns[0], columns[1]), columns[2]) < 1.0 - 1.0e-6:
            raise ValueError("BRUSH_POSE_REFERENCE_FRAME_NOT_RIGHT_HANDED")
        axial = self.station_axial_m
        if any(not isfinite(value) or value < 0.0 for value in axial):
            raise ValueError("BRUSH_POSE_REFERENCE_STATION_INVALID")
        # Sequential extension stacks the section exits when the mast is
        # contracted, so the stations may coincide. They may not cross.
        if any(
            later < earlier for earlier, later in zip(axial, axial[1:], strict=False)
        ):
            raise ValueError("BRUSH_POSE_REFERENCE_STATIONS_NOT_INCREASING")
        if self.tip_axial_m < axial[-1]:
            raise ValueError("BRUSH_POSE_REFERENCE_TIP_BEHIND_THE_LAST_STATION")
        return self


class MarkerDetection(BaseModel):
    """One marker's centroid in one exposure, identified by its modulation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    marker_id: str = Field(min_length=1, max_length=32)
    modulation_hz: Annotated[float, Field(gt=0.0, lt=1000.0)]
    pixel: tuple[float, float]

    @model_validator(mode="after")
    def require_a_finite_centroid(self) -> "MarkerDetection":
        if not all(isfinite(value) for value in self.pixel):
            raise ValueError("BRUSH_POSE_CENTROID_NOT_FINITE")
        return self


class BrushPoseFrame(BaseModel):
    """One exposure: the detections, the camera pose, and the reference."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reference: MastReference
    camera_position_robot_m: Vector3
    # The optical frame: x right, y down, z forward, in the robot frame.
    camera_orientation_wxyz: QuaternionWxyz
    # The head frame in the robot frame, from the head inertial unit. It is an
    # input, not a camera measurement.
    head_orientation_wxyz: QuaternionWxyz
    detections: tuple[MarkerDetection, ...]
    captured_at_s: Annotated[float, Field(ge=0.0)]


class BrushPoseEstimate(BaseModel):
    """One channel output, with the channel state that decides whether it is spendable."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    rig_revision: str = Field(min_length=1, max_length=64)
    channel_state: ChannelState
    reason: BrushPoseRefusalReason | None = None
    captured_at_s: Annotated[float, Field(ge=0.0)] | None = None
    age_s: Annotated[float, Field(ge=0.0)] | None = None
    head_origin_robot_m: Vector3 | None = None
    head_orientation_wxyz: QuaternionWxyz | None = None
    face_direction_robot: Vector3 | None = None
    lateral_direction_robot: Vector3 | None = None
    station_offsets_robot_m: tuple[Vector3, ...] = ()
    tip_deflection_robot_m: Vector3 | None = None
    position_error_bound_m: Annotated[float, Field(ge=0.0)] | None = None
    orientation_error_bound_deg: Annotated[float, Field(ge=0.0)] | None = None
    residual_m: Annotated[float, Field(ge=0.0)] | None = None
    source_set: tuple[BrushPoseSource, ...] = ()

    @model_validator(mode="after")
    def require_a_reason_only_when_unavailable(self) -> "BrushPoseEstimate":
        if self.channel_state is ChannelState.AVAILABLE:
            if self.reason is not None:
                raise ValueError("BRUSH_POSE_AVAILABLE_ESTIMATE_HAS_A_REASON")
            if (
                self.captured_at_s is None
                or self.age_s is None
                or self.head_origin_robot_m is None
                or self.head_orientation_wxyz is None
                or self.face_direction_robot is None
                or self.lateral_direction_robot is None
                or self.tip_deflection_robot_m is None
                or self.position_error_bound_m is None
                or self.orientation_error_bound_deg is None
                or not self.station_offsets_robot_m
            ):
                raise ValueError("BRUSH_POSE_AVAILABLE_ESTIMATE_IS_INCOMPLETE")
        elif self.reason is None:
            raise ValueError("BRUSH_POSE_UNAVAILABLE_ESTIMATE_NEEDS_A_REASON")
        elif (
            self.head_origin_robot_m is not None
            or self.head_orientation_wxyz is not None
            or self.station_offsets_robot_m
            or self.tip_deflection_robot_m is not None
        ):
            raise ValueError("BRUSH_POSE_UNAVAILABLE_ESTIMATE_CARRIES_NO_MEASUREMENT")
        return self
