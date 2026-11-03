"""The mast-mode markers show the expected point and the measured one."""

from __future__ import annotations

import numpy as np

from robot_cleaner.simulation.models import ActuatorId, ReviewMarker
from robot_cleaner.simulation.mujoco.backend import build_mujoco_backend
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.viewer import (
    EXPECTED_MARKER_ID,
    MEASURED_MARKER_ID,
    append_markers,
    brush_markers,
    marker_gap_m,
)


def _marker() -> ReviewMarker:
    return ReviewMarker(
        marker_id="brush.expected",
        centre_m=(1.0, 2.0, 3.0),
        radius_m=0.02,
        rgba=(1.0, 0.85, 0.1, 0.85),
    )


def test_the_expected_marker_is_the_rigid_brush_point() -> None:
    backend = build_mujoco_backend()
    joints = backend.observe_joint_positions()
    kinematics = measure_mast_kinematics(backend)
    expected = kinematics.brush_point(
        joints.get(ActuatorId.MAST_YAW, 0.0),
        joints.get(ActuatorId.MAST_ELEVATION, 0.0),
        joints.get(ActuatorId.MAST_EXTENSION, 0.0),
    )

    markers = brush_markers(backend)

    assert [marker.marker_id for marker in markers] == [
        EXPECTED_MARKER_ID,
        MEASURED_MARKER_ID,
    ]
    assert np.allclose(markers[0].centre_m, expected, atol=1.0e-9)
    assert np.allclose(
        markers[1].centre_m, backend.brush_center_world_frame(), atol=1.0e-9
    )
    backend.close()


def test_the_markers_coincide_while_the_boom_is_unloaded() -> None:
    backend = build_mujoco_backend()

    # The marker pair is a diagnostic for what the rigid model does not know.
    # The bed's shape is already inside the model, so at rest the two points
    # agree; a gap here would mean the marker had become a constant offset and
    # stopped saying anything about a real run.
    assert marker_gap_m(brush_markers(backend)) < 0.01
    backend.close()


def test_the_expected_marker_uses_the_applied_pose() -> None:
    """Yellow answers "where I commanded", so a lead is drawn, not hidden."""
    backend = build_mujoco_backend()
    backend.set_mast_pose(extension_m=1.2, elevation_rad=0.40)
    backend.step(20)
    applied = backend.mast_setpoint()
    joints = backend.observe_joint_positions()
    kinematics = measure_mast_kinematics(backend)
    from_applied = kinematics.brush_point(*applied)
    from_measured = kinematics.brush_point(
        joints.get(ActuatorId.MAST_YAW, 0.0),
        joints.get(ActuatorId.MAST_ELEVATION, 0.0),
        joints.get(ActuatorId.MAST_EXTENSION, 0.0),
    )

    markers = brush_markers(backend)

    assert np.allclose(markers[0].centre_m, from_applied, atol=1.0e-9)
    assert not np.allclose(markers[0].centre_m, from_measured, atol=1.0e-3)
    backend.close()


def test_the_gap_needs_exactly_two_markers() -> None:
    marker = _marker()

    assert marker_gap_m((marker,)) == 0.0
    assert marker_gap_m((marker, marker)) == 0.0


def test_a_marker_is_appended_to_the_view_scene_and_not_the_mechanism() -> None:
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

    skipped = append_markers(mujoco, scene, (_marker(),))

    assert skipped == 0
    assert int(scene.ngeom) == before + 1
    assert int(backend.mechanism.ngeom) == compiled_before
    geom = scene.geoms[before]
    assert geom.type == mujoco.mjtGeom.mjGEOM_SPHERE
    assert np.allclose(geom.size, (0.02, 0.02, 0.02))
    assert np.allclose(geom.pos, (1.0, 2.0, 3.0))
    assert np.allclose(geom.rgba, (1.0, 0.85, 0.1, 0.85), atol=1.0e-6)
    backend.close()


def test_a_full_view_scene_reports_the_markers_it_could_not_draw() -> None:
    mujoco = native_mujoco()
    backend = build_mujoco_backend()
    scene = mujoco.MjvScene(backend.mechanism, maxgeom=8)
    scene.ngeom = scene.maxgeom

    skipped = append_markers(mujoco, scene, (_marker(), _marker()))

    assert skipped == 2
    assert int(scene.ngeom) == int(scene.maxgeom)
    backend.close()
