"""Review boxes are compiled or appended for a review, never colliding."""

from __future__ import annotations

import numpy as np

from robot_cleaner.simulation.models import ReviewBox
from robot_cleaner.simulation.mujoco.backend import build_mujoco_backend
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.scene import REVIEW_GEOM_GROUP
from robot_cleaner.simulation.mujoco.viewer import append_review_boxes


def _box() -> ReviewBox:
    return ReviewBox(
        box_id="plan.stroke.0",
        centre_m=(0.0, 0.0, 1.0),
        quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        half_size_m=(0.45, 0.004, 0.002),
        rgba=(0.12, 0.47, 0.71, 1.0),
    )


def test_a_compiled_review_box_is_a_visual_geom_the_panel_can_toggle() -> None:
    mujoco = native_mujoco()
    base = build_mujoco_backend()
    count = int(base.mechanism.ngeom)
    base.close()
    backend = build_mujoco_backend(review_boxes=(_box(),))
    mechanism = backend.mechanism

    geom = mechanism.geom("plan.stroke.0")

    assert int(mechanism.ngeom) == count + 1
    assert geom.name == "plan.stroke.0"
    assert int(mechanism.geom_type[geom.id]) == mujoco.mjtGeom.mjGEOM_BOX
    assert int(mechanism.geom_group[geom.id]) == REVIEW_GEOM_GROUP
    assert int(mechanism.geom_contype[geom.id]) == 0
    assert int(mechanism.geom_conaffinity[geom.id]) == 0
    assert np.allclose(mechanism.geom_size[geom.id], (0.45, 0.004, 0.002))
    assert np.allclose(mechanism.geom_pos[geom.id], (0.0, 0.0, 1.0))
    backend.close()


def test_the_box_is_appended_to_the_view_scene_and_not_the_mechanism() -> None:
    mujoco = native_mujoco()
    backend = build_mujoco_backend()
    scene = mujoco.MjvScene(backend.mechanism, maxgeom=20000)
    mujoco.mjv_updateScene(
        backend.mechanism,
        backend.data,
        mujoco.MjvOption(),
        mujoco.MjvPerturb(),
        mujoco.MjvCamera(),
        mujoco.mjtCatBit.mjCAT_ALL.value,
        scene,
    )
    before = int(scene.ngeom)
    compiled_before = int(backend.mechanism.ngeom)

    skipped = append_review_boxes(mujoco, scene, (_box(),))

    assert skipped == 0
    assert int(scene.ngeom) == before + 1
    assert int(backend.mechanism.ngeom) == compiled_before
    geom = scene.geoms[before]
    assert geom.type == mujoco.mjtGeom.mjGEOM_BOX
    assert np.allclose(geom.size, (0.45, 0.004, 0.002))
    assert np.allclose(geom.pos, (0.0, 0.0, 1.0))
    assert np.allclose(geom.rgba, (0.12, 0.47, 0.71, 1.0), atol=1.0e-6)
    backend.close()


def test_a_full_view_scene_reports_the_boxes_it_could_not_draw() -> None:
    mujoco = native_mujoco()
    backend = build_mujoco_backend()
    scene = mujoco.MjvScene(backend.mechanism, maxgeom=8)
    scene.ngeom = scene.maxgeom

    skipped = append_review_boxes(mujoco, scene, (_box(), _box()))

    assert skipped == 2
    assert int(scene.ngeom) == int(scene.maxgeom)
    backend.close()
