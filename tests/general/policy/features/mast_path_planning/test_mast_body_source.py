"""The planner's body source is the measured mast, dressed as its search types."""

from __future__ import annotations

import numpy as np

from robot_cleaner.policy.features.mast_path_planning.body_source import (
    MastKinematicsBodySource,
)
from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics


def _kinematics() -> MastKinematics:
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


def test_the_source_places_the_measured_mast_at_every_pose() -> None:
    poses = np.array([[0.0, 0.0, 0.0], [0.4, 0.5, 0.3]])

    bodies = MastKinematicsBodySource(_kinematics()).bodies(poses)

    assert bodies.centers_m.shape == (2, 4, 3)
    assert bodies.half_extents_m.shape == (2, 4, 3)
    assert bodies.tips.tolist() == [False, False, False, True]
