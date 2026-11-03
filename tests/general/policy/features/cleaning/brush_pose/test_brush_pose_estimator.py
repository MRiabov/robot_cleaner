"""The optical channel's estimator, on geometry with a known answer.

The camera is ideal here on purpose: every centroid is the exact projection of a
marker whose true position the test placed. The rotation is the head inertial
unit's input, so what the test checks is whether the ray-plane geometry, the
translation solve, and the channel state recover that position, and whether each
way the chain can fail is refused by name rather than absorbed.
"""

from __future__ import annotations

from math import cos, radians, sin

import numpy as np
import pytest

from robot_cleaner.policy.features.cleaning.brush_pose.estimator import (
    BrushPoseEstimator,
    optical_rotation,
    rotation_from_yaw_pitch,
    rotation_to_quaternion,
)
from robot_cleaner.policy.features.cleaning.brush_pose.models import (
    BrushPoseContract,
    BrushPoseEstimate,
    BrushPoseFrame,
    BrushPoseRefusalReason,
    BrushPoseRig,
    MarkerDetection,
    MastReference,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.simulation.infrastructure.bindings.brush_pose_binding import (
    home_view_angles,
    ideal_brush_pose_rig,
)

PIVOT = np.array([-0.27, 0.0, 0.315])
CAMERA = np.array([0.1, 0.13, 0.525])
SLIDES = (0.3, 0.3, 0.3, 0.3)
ZERO = np.zeros(3)


def _rig() -> tuple[BrushPoseRig, np.ndarray]:
    yaw, pitch = home_view_angles(
        camera_position_robot_m=tuple(CAMERA), pivot_robot_m=tuple(PIVOT)
    )
    rig = ideal_brush_pose_rig(
        section_count=len(SLIDES), home_yaw_rad=yaw, home_pitch_rad=pitch
    )
    return rig, optical_rotation(rotation_from_yaw_pitch(yaw, pitch))


def _station_axial() -> list[float]:
    stations = [1.5]
    for slide in SLIDES[:-1]:
        stations.append(stations[-1] + slide)
    return stations


def _frame(
    *,
    elevation_deg: float = 55.0,
    deflection: tuple[float, float, float] = (0.0, 0.04, 0.0),
    station_offsets: tuple[tuple[float, float, float], ...] | None = None,
    captured_at_s: float = 10.0,
    drop: frozenset[str] = frozenset(),
    wrong_frequency_id: str | None = None,
) -> BrushPoseFrame:
    rig, camera_rotation = _rig()
    elevation = radians(elevation_deg)
    axis = np.array([sin(elevation), 0.0, cos(elevation)])
    face = np.array([cos(elevation), 0.0, -sin(elevation)])
    lateral = np.cross(axis, face)
    stations = _station_axial()
    tip = stations[-1] + SLIDES[-1]
    head_origin = PIVOT + axis * tip + np.asarray(deflection, dtype=float)
    head_rotation = np.column_stack((face, lateral, axis))
    offsets = station_offsets or tuple(tuple(ZERO) for _ in stations)
    world = {}
    for index, marker in enumerate(rig.section_markers):
        mount = head_rotation @ np.asarray(marker.mount_offset_station_m, dtype=float)
        world[marker.marker_id] = (
            PIVOT
            + axis * stations[index]
            + mount
            + np.asarray(offsets[index], dtype=float)
        )
    for marker in rig.carrier_markers:
        world[marker.marker_id] = head_origin + head_rotation @ np.asarray(
            marker.head_position_m, dtype=float
        )
    fx, fy = rig.intrinsics.focal_length_px
    cx, cy = rig.intrinsics.principal_point_px
    detections = []
    for marker in (*rig.section_markers, *rig.carrier_markers):
        if marker.marker_id in drop:
            continue
        local = camera_rotation.T @ (world[marker.marker_id] - CAMERA)
        detections.append(
            MarkerDetection(
                marker_id=marker.marker_id,
                modulation_hz=(
                    marker.modulation_hz + 7.0
                    if marker.marker_id == wrong_frequency_id
                    else marker.modulation_hz
                ),
                pixel=(
                    cx + fx * local[0] / local[2],
                    cy + fy * local[1] / local[2],
                ),
            )
        )
    return BrushPoseFrame(
        reference=MastReference(
            pivot_robot_m=tuple(PIVOT),
            station_frame_robot=(
                tuple(head_rotation[:, 0]),
                tuple(head_rotation[:, 1]),
                tuple(head_rotation[:, 2]),
            ),
            station_axial_m=tuple(stations),
            tip_axial_m=tip,
        ),
        camera_position_robot_m=tuple(CAMERA),
        camera_orientation_wxyz=rotation_to_quaternion(camera_rotation),
        head_orientation_wxyz=rotation_to_quaternion(head_rotation),
        detections=tuple(detections),
        captured_at_s=captured_at_s,
    )


def _estimate(frame: BrushPoseFrame, *, now_s: float = 10.05) -> BrushPoseEstimate:
    rig, _ = _rig()
    return BrushPoseEstimator(rig, BrushPoseContract()).estimate(frame, now_s=now_s)


def test_the_ideal_chain_recovers_the_head_and_the_deflection() -> None:
    estimate = _estimate(_frame())

    assert estimate.channel_state is ChannelState.AVAILABLE
    elevation = radians(55.0)
    axis = np.array([sin(elevation), 0.0, cos(elevation)])
    expected = (
        PIVOT + axis * (_station_axial()[-1] + SLIDES[-1]) + np.array([0.0, 0.04, 0.0])
    )
    assert estimate.head_origin_robot_m is not None
    assert np.allclose(estimate.head_origin_robot_m, expected, atol=1.0e-6)
    assert estimate.tip_deflection_robot_m is not None
    assert np.allclose(estimate.tip_deflection_robot_m, [0.0, 0.04, 0.0], atol=1.0e-6)
    assert estimate.position_error_bound_m is not None
    assert estimate.position_error_bound_m <= 0.005
    assert estimate.orientation_error_bound_deg == 0.5


def test_the_station_markers_recover_the_shape_the_mast_actually_holds() -> None:
    offsets = (
        (0.0, 0.010, 0.0),
        (0.0, 0.020, 0.0),
        (0.0, 0.030, 0.0),
        (0.0, 0.040, 0.0),
    )
    estimate = _estimate(_frame(station_offsets=offsets))

    assert estimate.channel_state is ChannelState.AVAILABLE
    assert np.allclose(estimate.station_offsets_robot_m, offsets, atol=1.0e-6)


def test_a_missing_marker_is_refused_by_name() -> None:
    estimate = _estimate(_frame(drop=frozenset({"mast_section_2"})))

    assert estimate.channel_state is ChannelState.FAILED
    assert estimate.reason is BrushPoseRefusalReason.MISSING_MARKER
    assert estimate.head_origin_robot_m is None


def test_a_marker_that_blinks_at_the_wrong_frequency_is_not_believed() -> None:
    estimate = _estimate(_frame(wrong_frequency_id="carrier_3"))

    assert estimate.channel_state is ChannelState.FAILED
    assert estimate.reason is BrushPoseRefusalReason.MARKER_IDENTITY_MISMATCH


def test_a_stale_capture_is_not_spendable() -> None:
    estimate = _estimate(_frame(), now_s=10.5)

    assert estimate.channel_state is ChannelState.STALE
    assert estimate.reason is BrushPoseRefusalReason.STALE_MEASUREMENT


def test_a_deflection_beyond_the_mechanism_envelope_is_refused() -> None:
    estimate = _estimate(_frame(deflection=(0.0, 0.40, 0.0)))

    assert estimate.channel_state is ChannelState.FAILED
    assert estimate.reason is BrushPoseRefusalReason.OVER_BOUND


def test_the_position_bound_carries_the_inertial_rotation_bias() -> None:
    estimate = _estimate(_frame())
    rig, _ = _rig()

    radius = max(
        float(np.linalg.norm(np.asarray(marker.head_position_m, dtype=float)))
        for marker in rig.carrier_markers
    )
    bias = radius * sin(radians(0.5))
    assert estimate.orientation_error_bound_deg == 0.5
    assert estimate.position_error_bound_m is not None
    assert estimate.position_error_bound_m > bias
    assert estimate.position_error_bound_m <= 0.005
    assert radius > 0.2


@pytest.mark.parametrize("elevation_deg", (30.0, 45.0, 70.0, 80.0))
def test_the_chain_holds_across_the_working_elevation_band(
    elevation_deg: float,
) -> None:
    estimate = _estimate(_frame(elevation_deg=elevation_deg))

    assert estimate.channel_state is ChannelState.AVAILABLE
    assert estimate.position_error_bound_m is not None
    assert estimate.position_error_bound_m <= 0.005
