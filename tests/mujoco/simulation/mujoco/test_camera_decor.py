# ruff: noqa: ANN401
# The MuJoCo model and data handles are C objects with no Python stub, so the
# helpers below take them as `Any`.
"""Every modelled camera sits on the lens its housing draws.

The camera bodies carry a collidable housing with a visual-only lens barrel
pointing along the housing's `+X`. The MuJoCo camera is added to that body, and
at the body
centre it stood `44 mm` behind its own lens, the three drive cameras looked down
the body's `-Z` while their lenses pointed forward, and the head camera's frame
was rolled `90` degrees. A camera is now the lens the decoration draws, so a
camera frame and the housing a reviewer sees are the same camera.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.simulation.mujoco.models import RobotBuildOptions
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import build_robot_spec

CAMERA_BODIES = (
    "front_chassis_camera",
    "rear_chassis_camera",
    "elevated_camera",
    "cleaning_head_camera",
)
CORNER_SIGNS = np.array(
    [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=float
)
# The URDF writes the lens's quarter turn as the four-decimal `1.5708`, which is
# `3.7e-6 rad` off the exact quaternion the build gives the camera; the checks
# are for placement, not for that truncation.
TOLERANCE_M = 1.0e-5


def _built() -> tuple[Any, Any]:
    mujoco = native_mujoco()
    model = build_robot_spec(RobotBuildOptions()).spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return model, data


def _camera_of(model: Any, body: int) -> int:
    (camera,) = [
        index for index in range(model.ncam) if int(model.cam_bodyid[index]) == body
    ]
    return camera


def _lens_of(model: Any, body: int) -> int:
    mujoco = native_mujoco()
    (lens,) = [
        geom
        for geom in range(model.ngeom)
        if int(model.geom_bodyid[geom]) == body
        and int(model.geom_type[geom]) == mujoco.mjtGeom.mjGEOM_CYLINDER
    ]
    return lens


def test_every_camera_sits_on_its_housings_lens_face() -> None:
    """The camera is on the outer lens face and looks along the lens axis."""
    model, data = _built()
    for body_name in CAMERA_BODIES:
        body = int(model.body(body_name).id)
        lens = _lens_of(model, body)
        camera = _camera_of(model, body)
        axis = data.geom_xmat[lens].reshape(3, 3)[:, 2]
        face = data.geom_xpos[lens] + axis * float(model.geom_size[lens][1])
        assert np.allclose(data.cam_xpos[camera], face, atol=TOLERANCE_M), body_name
        view = -data.cam_xmat[camera].reshape(3, 3)[:, 2]
        assert np.allclose(view, axis, atol=TOLERANCE_M), body_name


def test_no_camera_draws_its_own_housing_in_front_of_itself() -> None:
    """The decoration is behind the lens, so its own frame never shows it."""
    model, data = _built()
    for body_name in CAMERA_BODIES:
        body = int(model.body(body_name).id)
        camera = _camera_of(model, body)
        view = -data.cam_xmat[camera].reshape(3, 3)[:, 2]
        origin = data.cam_xpos[camera]
        for geom in range(model.ngeom):
            if int(model.geom_bodyid[geom]) != body:
                continue
            half = model.geom_aabb[geom][3:6]
            corners = (
                data.geom_xmat[geom].reshape(3, 3) @ (CORNER_SIGNS * half).T
            ).T + data.geom_xpos[geom]
            forward = float(np.max((corners - origin) @ view))
            assert forward <= TOLERANCE_M, (
                f"{body_name} draws {model.geom(geom).name or geom} "
                f"{forward:.3f} m in front of its own camera"
            )
