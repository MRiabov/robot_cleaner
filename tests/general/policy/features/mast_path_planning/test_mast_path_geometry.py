"""The clearance between a body and a volume is exact, not sampled."""

from __future__ import annotations

import numpy as np
import pytest

from robot_cleaner.policy.features.mast_path_planning.geometry import (
    body_volume_clearance,
    box_corners,
    quaternion_to_matrix,
    segment_segment_distance,
)

_IDENTITY = np.eye(3)
_HALF = np.array([0.1, 0.1, 0.1])


def _clearance(
    center: np.ndarray,
    half: np.ndarray = _HALF,
    *,
    body_half: np.ndarray = _HALF,
    clearance_m: float = 0.0,
    rotation: np.ndarray | None = None,
    volume_rotation: np.ndarray | None = None,
) -> float:
    volume_rotations = _IDENTITY if volume_rotation is None else volume_rotation
    return float(
        body_volume_clearance(
            np.zeros(3),
            _IDENTITY if rotation is None else rotation,
            body_half,
            center[None, :],
            volume_rotations[None, :, :],
            half[None, :],
            np.array([clearance_m]),
        )[0]
    )


def test_two_separated_boxes_keep_their_gap() -> None:
    assert _clearance(np.array([1.0, 0.0, 0.0])) == pytest.approx(0.8)


def test_the_class_clearance_comes_off_the_gap() -> None:
    assert _clearance(np.array([1.0, 0.0, 0.0]), clearance_m=0.05) == pytest.approx(
        0.75
    )


def test_a_body_inside_the_clearance_is_negative() -> None:
    assert _clearance(np.array([0.15, 0.0, 0.0])) == pytest.approx(-0.05)


def test_a_body_swallowed_by_a_volume_is_negative() -> None:
    assert _clearance(np.zeros(3), half=np.array([0.4, 0.4, 0.4])) < -0.2


def test_a_diagonal_gap_is_measured_between_corners() -> None:
    # Opposite corners: the gap is the vector between them.
    gap = _clearance(np.array([0.3, 0.3, 0.0]), half=np.array([0.05, 0.05, 0.05]))
    assert gap == pytest.approx(np.hypot(0.15, 0.15), abs=1.0e-9)


def test_a_rotated_volume_is_seen_as_rotated() -> None:
    quarter = quaternion_to_matrix(np.array([np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5)]))
    unrotated = _clearance(np.array([1.0, 0.0, 0.0]), volume_rotation=_IDENTITY)
    rotated = _clearance(np.array([1.0, 0.0, 0.0]), volume_rotation=quarter)
    assert rotated < unrotated


def test_the_edge_test_does_not_change_a_vertex_answer() -> None:
    # A gap inside the near field runs the edge-pair test as well; the answer
    # must stay the vertex gap.
    assert _clearance(np.array([0.5, 0.0, 0.0])) == pytest.approx(0.3)


def test_segments_are_clamped_to_their_ends() -> None:
    distance = segment_segment_distance(
        np.array([0.0, 0.0, 0.0]),
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 0.5, 0.0]),
        np.array([1.0, 0.5, 0.0]),
    )
    assert float(distance) == pytest.approx(0.5)


def test_the_box_corners_are_the_eight_of_the_box() -> None:
    corners = box_corners(np.zeros(3), _IDENTITY, _HALF)
    assert corners.shape == (8, 3)
    assert np.allclose(np.abs(corners), 0.1)
