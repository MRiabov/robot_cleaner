# ruff: noqa: ANN401
# The MuJoCo model and data handles are C objects with no Python stub, so the
# helpers below take them as `Any`.
"""The cleaning-head camera looks forward from behind the head, set back.

The camera used to sit on the cleaning head above the brush, where the housing
stood over the contact face and hid about half of it. It is now fixed to the
mast on two rods behind the head, at the head's bottom edge, with the housing's
forward face at least `0.25 m` behind the mast's forward edge, so the brush and
the head are the only parts that reach the pane.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
from robot_cleaner.simulation.mujoco.models import RobotBuildOptions
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import (
    CAMERA_FOVY_DEG,
    build_robot_spec,
)

CORNER_SIGNS = np.array(
    [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=float
)
CAMERA_SETBACK_M = 0.25


def _built() -> tuple[Any, Any]:
    mujoco = native_mujoco()
    model = build_robot_spec(RobotBuildOptions()).spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return model, data


def test_the_head_camera_looks_where_the_cleaning_face_points() -> None:
    """The lens looks along the head's `+X`, at the pane, not down the mast."""
    model, data = _built()
    camera = next(
        index
        for index in range(model.ncam)
        if model.camera(index).name == "cleaning_head_camera"
    )
    head = model.body("cleaning_head").id
    view = -data.cam_xmat[camera].reshape(3, 3)[:, 2]
    cleaning_face = data.xmat[head].reshape(3, 3)[:, 0]
    assert float(np.dot(view, cleaning_face)) > 0.999, (
        f"camera looks at {view.round(3)}, face at {cleaning_face.round(3)}"
    )


def test_no_head_part_reaches_past_the_bristle_tips() -> None:
    """The brush meets the pane first, not the head box or a tuft."""
    model, data = _built()
    head = model.body("cleaning_head").id
    rotation = data.xmat[head].reshape(3, 3)
    tips_m = BrushParameters().tip_radius_m
    bodies = {"cleaning_head"}
    for geom in range(model.ngeom):
        name = model.body(model.geom_bodyid[geom]).name
        if not (name in bodies or name.startswith("tuft_")):
            continue
        half = model.geom_aabb[geom][3:6]
        centre = model.geom_pos[geom]
        corners = (rotation @ ((CORNER_SIGNS * half) + centre).T).T + data.xpos[
            model.geom_bodyid[geom]
        ]
        forward = float(np.max((corners - data.xpos[head]) @ rotation[:, 0]))
        assert forward <= tips_m + 1.0e-6, (
            f"{name} reaches {forward:.3f} m forward, past the tips at {tips_m:.3f} m"
        )


def _camera_housing_forward_m(model: Any, data: Any) -> float:
    """The camera housing's forward-most point in the top mast section frame."""
    mujoco = native_mujoco()
    camera = int(model.body("cleaning_head_camera").id)
    mast = int(model.body("mast_extension_section_4").id)
    rotation = data.xmat[mast].reshape(3, 3)
    origin = data.xpos[mast]
    forward = -np.inf
    for geom in range(model.ngeom):
        if int(model.geom_bodyid[geom]) != camera:
            continue
        if int(model.geom_type[geom]) != mujoco.mjtGeom.mjGEOM_BOX:
            continue
        half = model.geom_aabb[geom][3:6]
        corners = (
            data.geom_xmat[geom].reshape(3, 3) @ (CORNER_SIGNS * half).T
        ).T + data.geom_xpos[geom]
        forward = max(forward, float(np.max((corners - origin) @ rotation[:, 0])))
    assert np.isfinite(forward), "cleaning_head_camera draws no housing box"
    return float(forward)


def _mast_forward_face_m(model: Any) -> float:
    """The top mast section's forward face, from the contact box it draws."""
    mujoco = native_mujoco()
    mast = int(model.body("mast_extension_section_4").id)
    for geom in range(model.ngeom):
        if int(model.geom_bodyid[geom]) != mast:
            continue
        if int(model.geom_type[geom]) != mujoco.mjtGeom.mjGEOM_BOX:
            continue
        if int(model.geom_contype[geom]) == 0:
            continue
        return float(model.geom_aabb[geom][3])
    raise AssertionError("the top mast section draws no contact box")


def _head_half_height_m(model: Any) -> float:
    """The head's half height, from the contact boxes it draws."""
    mujoco = native_mujoco()
    head = int(model.body("cleaning_head").id)
    halves = [
        float(model.geom_aabb[geom][5])
        for geom in range(model.ngeom)
        if int(model.geom_bodyid[geom]) == head
        and int(model.geom_type[geom]) == mujoco.mjtGeom.mjGEOM_BOX
        and int(model.geom_contype[geom]) != 0
    ]
    assert halves, "the cleaning head draws no contact box"
    return max(halves)


def test_the_cleaning_head_camera_is_fixed_to_the_mast() -> None:
    """A brush swivel or a head change cannot move the camera."""
    model, _ = _built()
    camera = int(model.body("cleaning_head_camera").id)
    mast = int(model.body("mast_extension_section_4").id)
    assert int(model.body(camera).parentid[0]) == mast


def test_the_cleaning_head_camera_is_at_the_head_bottom() -> None:
    """The camera sits behind the head at its bottom edge, not on its top."""
    model, data = _built()
    head = int(model.body("cleaning_head").id)
    camera = int(model.body("cleaning_head_camera").id)
    height = float(
        (data.xpos[camera] - data.xpos[head]) @ data.xmat[head].reshape(3, 3)[:, 2]
    )
    assert height <= -_head_half_height_m(model) + 1.0e-6, (
        f"camera sits {height:.3f} m above the head centre"
    )


def test_the_cleaning_head_camera_has_a_wide_field_of_view() -> None:
    """The lens sees the brush and the pane from the end of the rear boom."""
    model, _ = _built()
    camera = next(
        index
        for index in range(model.ncam)
        if model.camera(index).name == "cleaning_head_camera"
    )
    assert (
        float(model.camera(camera).fovy[0]) == CAMERA_FOVY_DEG["cleaning_head_camera"]
    )


def test_the_camera_housing_stays_behind_the_mast_forward_edge() -> None:
    """The housing is clear of the brush's contact envelope."""
    model, data = _built()
    forward = _camera_housing_forward_m(model, data)
    assert forward <= _mast_forward_face_m(model) - CAMERA_SETBACK_M + 1.0e-6, (
        f"camera housing reaches {forward:.3f} m in the mast frame"
    )
