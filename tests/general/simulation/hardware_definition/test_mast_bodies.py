"""The mast's bodies follow the measured pose, and the tips are the tip box."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from robot_cleaner.simulation.hardware_definition.brush import (
    BED_HALF_LENGTH_M,
    BrushParameters,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics
from robot_cleaner.simulation.hardware_definition.mast_bodies import (
    MastBodyClass,
    mast_bodies,
    mast_body_geometry,
)


def _kinematics() -> MastKinematics:
    """A vertical mast whose pivot sits at the world origin."""
    return MastKinematics(
        pivot_world_frame=np.zeros(3),
        chassis_rotation=np.eye(3),
        along_offset_m=1.5,
        side_offset_m=0.087,
        reference_extension_m=0.0,
        yaw_axis_point_world_frame=np.zeros(3),
        yaw_axis_direction_world_frame=np.array([0.0, 0.0, 1.0]),
        reference_yaw_rad=0.0,
    )


def test_the_boom_runs_from_the_pivot_to_the_boom_top() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[0.0, 0.0, 0.0]]))

    assert np.allclose(bodies.centers_m[0, 0], [0.0, 0.0, 0.75])
    assert np.allclose(bodies.half_extents_m[0, 0], [0.065, 0.065, 0.75])


def test_the_extension_fills_the_space_between_boom_and_head() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[0.0, 0.0, 0.4]]))

    assert np.allclose(bodies.centers_m[0, 1], [0.0, 0.0, 1.7])
    assert np.allclose(bodies.half_extents_m[0, 1], [0.05, 0.05, 0.2])
    assert np.allclose(bodies.centers_m[0, 2], [-0.027, 0.0, 1.9])


def test_the_tip_envelope_lands_on_the_declared_face_standoff() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[0.0, 0.4, 0.2]]))
    rotation = bodies.rotations[0, 3]
    side, boom = rotation[:, 1], rotation[:, 2]
    attach = bodies.centers_m[0, 1] + float(bodies.half_extents_m[0, 1, 2]) * boom

    forward = float((bodies.centers_m[0, 3] - attach) @ side)
    assert forward + float(bodies.half_extents_m[0, 3, 1]) == pytest.approx(0.10)


def test_the_tip_envelope_is_the_tip_arc_not_the_root_sector() -> None:
    parameters = BrushParameters()
    geometry = mast_body_geometry(parameters)
    half_arc = np.radians(parameters.carrier_arc_deg) / 2.0
    axis_to_face = parameters.brush_face_standoff_m - parameters.tip_radius_m

    # The near face is the tip arc's chord, not the carrier root: a box built
    # from `root_radius_m` reaches several centimetres behind the bed and
    # refuses lanes the tips clear.
    assert geometry.tip_offset_m[1] == pytest.approx(
        axis_to_face + 0.5 * parameters.tip_radius_m * (1.0 + np.cos(half_arc))
    )
    assert geometry.tip_half_extents_m[1] == pytest.approx(
        0.5 * parameters.tip_radius_m * (1.0 - np.cos(half_arc))
    )
    assert geometry.tip_half_extents_m[2] == pytest.approx(
        parameters.tip_radius_m * np.sin(half_arc)
    )


def test_the_tip_envelope_covers_the_end_face_tufts() -> None:
    parameters = BrushParameters()
    geometry = mast_body_geometry(parameters)

    assert geometry.tip_half_extents_m[0] == pytest.approx(
        BED_HALF_LENGTH_M
        + parameters.bristle_length_m
        * np.sin(np.radians(parameters.end_face_tuft_fan_deg))
    )


def test_the_brush_point_sits_inside_the_tip_envelope() -> None:
    kinematics = _kinematics()
    pose = np.array([0.0, 0.4, 0.2])
    bodies = mast_bodies(kinematics, pose[None, :])
    brush = kinematics.brush_point(pose[0], pose[1], pose[2])
    local = bodies.rotations[0, 3].T @ (brush - bodies.centers_m[0, 3])

    assert np.all(np.abs(local) <= bodies.half_extents_m[0, 3] + 1.0e-9)


def test_a_yaw_turns_the_head_around_the_mast() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[np.pi / 2.0, 0.0, 0.0]]))

    assert np.allclose(bodies.centers_m[0, 2], [0.0, -0.027, 1.5], atol=1.0e-9)


def test_the_bodies_are_oriented_boxes() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[0.3, 0.4, 0.2]]))
    rotation = bodies.rotations[0, 0]
    boom = bodies.centers_m[0, 0] / np.linalg.norm(bodies.centers_m[0, 0])

    assert np.allclose(rotation.T @ rotation, np.eye(3), atol=1.0e-9)
    assert np.allclose(rotation[:, 2], boom)


def test_only_the_tips_are_the_tips() -> None:
    bodies = mast_bodies(_kinematics(), np.array([[0.0, 0.3, 0.1]]))

    assert bodies.classes == (
        MastBodyClass.BOOM,
        MastBodyClass.EXTENSION,
        MastBodyClass.HEAD,
        MastBodyClass.TIPS,
    )
    assert bodies.tips.tolist() == [False, False, False, True]


def test_a_pose_that_shrinks_the_mast_below_the_boom_is_refused() -> None:
    kinematics = replace(_kinematics(), along_offset_m=1.0)

    with pytest.raises(ValueError, match="MAST_BODY_EXTENSION_SHORTENS_THE_BOOM"):
        mast_bodies(kinematics, np.array([[0.0, 0.0, 0.0]]))


def test_the_same_pose_places_the_same_bodies() -> None:
    kinematics = _kinematics()
    pose = np.array([[0.2, 0.5, 0.3]])

    first, second = mast_bodies(kinematics, pose), mast_bodies(kinematics, pose)

    assert np.array_equal(first.centers_m, second.centers_m)
    assert np.array_equal(first.half_extents_m, second.half_extents_m)
