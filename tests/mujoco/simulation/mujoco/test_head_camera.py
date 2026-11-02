"""The head camera looks over the brush, and nothing mounts past the bristles.

The camera used to sit at the centre of its own housing inside the bristle ring,
looking along the head's `-Z`, which is straight down the mast: every frame was a
mast with bristles round it. The housing also reached `0.110 m`, ten millimetres
past the bristle tips at `0.100 m`, so the housing would have met the pane
before the brush.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from robot_cleaner.simulation.hardware_definition.brush import BrushParameters
from robot_cleaner.simulation.mujoco.models import RobotBuildOptions
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import build_robot_spec

CORNER_SIGNS = np.array(
    [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=float
)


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
    """The brush meets the pane first, not the housing, the lens, or the mast."""
    model, data = _built()
    head = model.body("cleaning_head").id
    rotation = data.xmat[head].reshape(3, 3)
    tips_m = BrushParameters().tip_radius_m
    bodies = {"cleaning_head", "cleaning_head_camera"}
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
