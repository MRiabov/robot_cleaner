"""The optical channel on the built robot, against the simulator's own pose.

The estimator's ideal-chain test uses geometry the test placed. This one asks
the built mechanism: does the channel's estimate land on the head the simulator
actually moved, and does the channel report a loaded mast's deflection rather
than the rigid pose it was commanded?
"""

from __future__ import annotations

import numpy as np

from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measured_chassis_rotation
from robot_cleaner.simulation.mujoco.models import BASE_CLEARANCE_M, MuJoCoSpawn


def _settled_backend() -> MuJoCoBackend:
    backend = build_mujoco_backend(
        spawn=MuJoCoSpawn(
            x_m=0.0,
            y_m=0.0,
            z_m=BASE_CLEARANCE_M,
            mast_elevation_rad=0.8,
            mast_extension_m=3.0,
        ),
        seed=801,
    )
    backend.step(120)
    return backend


def test_the_channel_measures_the_built_head_and_the_loaded_mast() -> None:
    backend = _settled_backend()
    estimate = backend.brush_pose_estimate()
    assert estimate is not None
    assert estimate.channel_state is ChannelState.AVAILABLE
    assert estimate.head_origin_robot_m is not None
    assert estimate.tip_deflection_robot_m is not None

    snapshot = backend.observe()
    rotation = measured_chassis_rotation(snapshot)
    measured_head = rotation @ np.asarray(
        estimate.head_origin_robot_m, dtype=float
    ) + np.asarray(snapshot.chassis_position_m, dtype=float)
    true_head = np.asarray(
        backend.data.xpos[backend.binding.cleaning_head_body_id], dtype=float
    )
    assert float(np.linalg.norm(measured_head - true_head)) <= 0.002

    # The loaded mast bends under its own head and tube weight, so the test is
    # not comparing two copies of the rigid pose. The channel sees the bend from
    # the station markers, and the simulator reports it from its rigid tip. The
    # two references differ by the trunnion's own compliance: the channel
    # measures from the commanded pose, and the simulator from the bent pivot.
    assert snapshot.elastic_mast_deflection_magnitude_m is not None
    assert snapshot.elastic_mast_deflection_magnitude_m > 0.005
    measured_deflection = float(np.linalg.norm(estimate.tip_deflection_robot_m))
    assert (
        abs(measured_deflection - snapshot.elastic_mast_deflection_magnitude_m) <= 0.02
    )
    backend.close()


def test_the_channel_carrier_sector_agrees_with_the_simulator_sector() -> None:
    backend = _settled_backend()
    measured = backend.brush_carrier_pose_from_channel()
    truth = backend.brush_carrier_pose()
    backend.close()

    assert measured is not None
    assert (
        float(
            np.linalg.norm(
                np.asarray(measured.axis_point, dtype=float)
                - np.asarray(truth.axis_point, dtype=float)
            )
        )
        <= 0.002
    )
    assert (
        float(
            np.dot(
                np.asarray(measured.face_direction, dtype=float),
                np.asarray(truth.face_direction, dtype=float),
            )
        )
        > 0.9999
    )
