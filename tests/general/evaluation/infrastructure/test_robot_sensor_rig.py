"""M9 robot-mounted sensor-rig domain invariants."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraSpec,
    RobotMountedSensorRig,
)


def _camera(role: CameraRole) -> RobotMountedCameraSpec:
    return RobotMountedCameraSpec(
        role=role,
        sensor_id=role.value,
        sensor_frame_id=f"camera.{role.value}.optical",
        link_name=f"{role.value}_camera",
        link_from_sensor_translation_m=(0.04, 0.0, 0.0),
        resolution_px=(640, 480),
        vertical_fov_deg=60.0,
        near_plane_m=0.05,
        far_plane_m=40.0,
    )


def test_sensor_rig_requires_every_robot_camera_role_exactly_once() -> None:
    cameras = tuple(_camera(role) for role in CameraRole)

    rig = RobotMountedSensorRig(
        revision="sensor-rig-v1",
        robot_revision="robot-v1",
        robot_frame_id="robot.chassis",
        job_site_frame_id="job-site",
        cameras=cameras,
    )

    assert tuple(camera.role for camera in rig.cameras) == tuple(CameraRole)
    with pytest.raises(ValidationError, match="M9_SENSOR_RIG_ROLE_SET_INCOMPLETE"):
        RobotMountedSensorRig(
            revision="sensor-rig-v1",
            robot_revision="robot-v1",
            robot_frame_id="robot.chassis",
            job_site_frame_id="job-site",
            cameras=cameras[:-1],
        )


def test_sensor_rig_rejects_shared_optical_frames() -> None:
    cameras = list(_camera(role) for role in CameraRole)
    cameras[1] = cameras[1].model_copy(
        update={"sensor_frame_id": cameras[0].sensor_frame_id}
    )

    with pytest.raises(ValidationError, match="M9_SENSOR_RIG_FRAME_DUPLICATE"):
        RobotMountedSensorRig(
            revision="sensor-rig-v1",
            robot_revision="robot-v1",
            robot_frame_id="robot.chassis",
            job_site_frame_id="job-site",
            cameras=tuple(cameras),
        )
