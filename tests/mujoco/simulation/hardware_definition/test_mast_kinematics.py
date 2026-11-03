"""The measured kinematics follow the tip through the whole yaw range."""

from __future__ import annotations

import mujoco
import numpy as np

from robot_cleaner.simulation.hardware_definition.kinematics import (
    mast_extension_section_targets,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.models import (
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_PER_SECTION_MAX_M,
)

# The pivot stands `0.1198 m` from the turret axis on the built mechanism, so a
# model that holds it fixed is wrong by `59 mm` at half a radian of yaw. The
# residual below is the boom's own weight and the fit's error, and it grows with
# extension: `10.6 mm` at the full `2.0 m`, less at a working extension.
_ALLOWED_ERROR_M = 0.015


def _pose(
    backend: MuJoCoBackend, *, yaw: float, elevation: float, extension: float
) -> None:
    mechanism = backend.mechanism
    data = backend.data
    data.qpos[int(mechanism.joint("mast_yaw").qposadr[0])] = yaw
    data.qpos[int(mechanism.joint("mast_elevation").qposadr[0])] = elevation
    sections = mast_extension_section_targets(
        extension,
        section_count=len(MAST_EXTENSION_JOINTS),
        section_stroke_m=MAST_EXTENSION_PER_SECTION_MAX_M,
    )
    for name, value in zip(MAST_EXTENSION_JOINTS, sections, strict=True):
        data.qpos[int(mechanism.joint(name).qposadr[0])] = value
    # The upstream stubs omit the forward pass.
    mujoco.mj_forward(mechanism, data)  # pyrefly: ignore[missing-attribute]


def test_the_model_follows_the_measured_tip_through_the_yaw_range() -> None:
    backend = build_mujoco_backend()
    kinematics = measure_mast_kinematics(backend)
    worst = 0.0
    for elevation in (0.35, 0.80, 1.10):
        for extension in (0.0, 1.0, 2.0):
            for yaw in (-0.5, 0.0, 0.5):
                _pose(backend, yaw=yaw, elevation=elevation, extension=extension)
                predicted = kinematics.brush_point(yaw, elevation, extension)
                measured = np.asarray(backend.brush_center_world_frame())
                worst = max(worst, float(np.linalg.norm(predicted - measured)))
    backend.close()

    assert worst < _ALLOWED_ERROR_M
