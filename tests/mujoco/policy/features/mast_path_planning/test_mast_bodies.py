"""The measured mast places the boxes the planner will search."""

from __future__ import annotations

import numpy as np
import pytest

from robot_cleaner.policy.features.cleaning.window.cleaning import build_window_target
from robot_cleaner.policy.features.mast_path_planning.body_source import (
    MastKinematicsBodySource,
)
from robot_cleaner.simulation.models import ActuatorId
from robot_cleaner.simulation.mujoco.backend import MuJoCoSpawn, build_mujoco_backend
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

# The planter beside the front elevation is solid, so a 0.4 m stand-off leaves
# the left outrigger blocked below its deployment interlock.
_STANDOFF_M = 0.20


def test_the_stowed_mast_places_its_bodies_where_the_machine_is(
    scene_801: ResidentialSceneSpec,
) -> None:
    target = build_window_target(scene_801, scene_801.approach_poses[0].window_id)
    spawn = MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene_801.terrain.height_at_m(
            target.approach_x_m, target.approach_y_m
        ),
        heading_rad=target.heading_rad,
        standoff_m=_STANDOFF_M,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    ).model_copy(update={"stabilizer_m": 0.0})
    backend = build_mujoco_backend(scene=scene_801, spawn=spawn, seed=801)
    kinematics = measure_mast_kinematics(backend)
    joints = backend.observe_joint_positions()
    pose = np.array(
        [
            joints.get(ActuatorId.MAST_YAW, 0.0),
            joints.get(ActuatorId.MAST_ELEVATION, 0.0),
            joints.get(ActuatorId.MAST_EXTENSION, 0.0),
        ]
    )
    bodies = MastKinematicsBodySource(kinematics).bodies(pose[None, :])
    brush = np.asarray(backend.brush_center_world_frame(), dtype=float)
    head = np.asarray(
        backend.data.xpos[backend.binding.cleaning_head_body_id], dtype=float
    )
    tuft_centers = np.array(
        [position for position, _ in backend._tuft_samples()], dtype=float
    )
    backend.close()

    assert bodies.tips.tolist() == [False, False, False, True]
    assert bodies.centers_m.shape == (1, 4, 3)
    # The tip envelope is the bed: the measured mean tip is inside it.
    local = bodies.rotations[0, 3].T @ (brush - bodies.centers_m[0, 3])
    assert np.all(np.abs(local) <= bodies.half_extents_m[0, 3])
    # Every tuft tip, not just the mean, is inside the envelope the planner
    # searches. The end-face tufts lean past the last curved-face column.
    tufts_local = (tuft_centers - bodies.centers_m[0, 3]) @ bodies.rotations[0, 3]
    assert np.all(np.abs(tufts_local) <= bodies.half_extents_m[0, 3] + 1.0e-9)
    # The rigid head box follows the joint description, so a bent mast leaves a
    # measured offset; the stowed pose is nowhere near the loaded bend.
    assert float(np.linalg.norm(bodies.centers_m[0, 2] - head)) < 0.05
    assert kinematics.bodies.boom_length_m == pytest.approx(
        kinematics.along_offset_m - kinematics.reference_extension_m
    )
