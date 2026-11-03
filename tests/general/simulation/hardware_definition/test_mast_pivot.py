"""The elevation pivot swings on the turret axis, not about a fixed point."""

from __future__ import annotations

import numpy as np

from robot_cleaner.simulation.hardware_definition.kinematics import MastKinematics


def _kinematics() -> MastKinematics:
    """A mast whose elevation pivot stands `0.12 m` from the turret axis."""
    return MastKinematics(
        pivot_world_frame=(-0.12, 0.0, 0.0),
        chassis_rotation=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        along_offset_m=1.5,
        side_offset_m=0.0,
        reference_extension_m=0.0,
        yaw_axis_point_world_frame=(0.0, 0.0, 0.0),
        yaw_axis_direction_world_frame=(0.0, 0.0, 1.0),
        reference_yaw_rad=0.0,
    )


def test_the_measured_pivot_is_kept_at_the_measured_yaw() -> None:
    kinematics = _kinematics()

    assert np.allclose(kinematics.pivot_at(0.0), (-0.12, 0.0, 0.0))
    assert np.allclose(kinematics.pivot_at(1.0e-13), (-0.12, 0.0, 0.0))


def test_an_off_axis_pivot_swings_a_quarter_turn_with_the_turret() -> None:
    kinematics = _kinematics()

    pivot = kinematics.pivot_at(np.pi / 2.0)

    assert np.allclose(pivot, (0.0, -0.12, 0.0), atol=1.0e-9)


def test_a_concentric_mast_does_not_move_its_pivot() -> None:
    kinematics = _kinematics()
    concentric = MastKinematics(
        pivot_world_frame=(0.0, 0.0, 1.0),
        chassis_rotation=kinematics.chassis_rotation,
        along_offset_m=kinematics.along_offset_m,
        side_offset_m=kinematics.side_offset_m,
        reference_extension_m=kinematics.reference_extension_m,
        yaw_axis_point_world_frame=(0.0, 0.0, 0.0),
        yaw_axis_direction_world_frame=(0.0, 0.0, 1.0),
        reference_yaw_rad=0.0,
    )

    assert np.allclose(concentric.pivot_at(0.7), (0.0, 0.0, 1.0))
