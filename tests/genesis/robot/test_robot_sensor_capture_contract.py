"""M9 robot-mounted capture contracts without constructing Genesis."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from robot_cleaner.contracts.control.policy_observation import CameraCalibration
from robot_cleaner.evaluation.data.robot_sensor_rig import CameraRole
from robot_cleaner.simulation.genesis.environment.sensor_artifacts import (
    capture_all_camera_channels,
)
from robot_cleaner.simulation.genesis.environment.sensor_capture import (
    M9_ROBOT_MOUNTED_SENSOR_RIG,
    _attach_and_calibrate,
    _relative_sensor_pose,
)


class FakeEntity:
    def __init__(self, index: int) -> None:
        self.idx = index


class FakeVisualizer:
    segmentation_idx_dict = {0: -1, 1: 10, 2: 99}


class FakeCamera:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self._visualizer = FakeVisualizer()
        self.attached_link: FakeLink | None = None
        self.offset: object | None = None
        self.moved = False

    def attach(self, rigid_link: object, offset_T: object) -> None:
        self.attached_link = rigid_link  # type: ignore[assignment]
        self.offset = offset_T

    def move_to_attach(self) -> None:
        self.moved = True

    def render(self, **kwargs: object) -> tuple[object, object, object, object]:
        assert kwargs == {
            "rgb": True,
            "depth": True,
            "segmentation": True,
            "colorize_seg": False,
            "normal": True,
            "force_render": True,
        }
        rgb = np.full((self.height, self.width, 3), 127, dtype=np.uint8)
        depth = np.full((self.height, self.width), 2.5, dtype=np.float32)
        semantic = np.ones((self.height, self.width), dtype=np.int32)
        semantic[:, -1] = 2
        normal = np.zeros((self.height, self.width, 3), dtype=np.float32)
        return rgb, depth, semantic, normal


class FakeLink:
    def __init__(
        self,
        name: str,
        position: tuple[float, float, float],
        quaternion: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0),
    ) -> None:
        self.name = name
        self.position = position
        self.quaternion = quaternion

    def get_pos(self) -> object:
        return np.asarray([self.position])

    def get_quat(self) -> object:
        return np.asarray([self.quaternion])


class FakeRobot:
    idx = 99

    def __init__(self) -> None:
        self.links = tuple(
            [FakeLink("chassis", (1.0, 2.0, 3.0))]
            + [
                FakeLink(spec.link_name, (1.4 + index, 2.0, 3.1))
                for index, spec in enumerate(M9_ROBOT_MOUNTED_SENSOR_RIG.cameras)
            ]
        )


def _calibration(role: CameraRole, width: int, height: int) -> CameraCalibration:
    return CameraCalibration(
        sensor_id=role.value,
        sensor_frame_id=f"camera.{role.value}.optical",
        robot_frame_id="robot.chassis",
        site_frame_id="site",
        width_px=width,
        height_px=height,
        focal_length_px=(10.0, 10.0),
        principal_point_px=(width / 2.0, height / 2.0),
        robot_from_sensor_translation_m=(0.0, 0.0, 0.0),
        robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
    )


def test_capture_separates_policy_payloads_from_simulator_training_truth(
    tmp_path: Path,
) -> None:
    width, height = 8, 6
    cameras = {role: FakeCamera(width, height) for role in CameraRole}
    calibrations = {role: _calibration(role, width, height) for role in CameraRole}

    captures, review_digests = capture_all_camera_channels(
        cameras,
        calibrations,
        {"house.wall": FakeEntity(10)},  # type: ignore[arg-type]
        FakeRobot(),
        tmp_path,
    )

    assert len(captures) == len(CameraRole)
    for capture in captures:
        role_dir = tmp_path / capture.role.value
        assert (role_dir / "policy" / "rgb.png").is_file()
        assert (role_dir / "policy" / "depth.npy").is_file()
        assert not (role_dir / "policy" / "semantic.npy").exists()
        assert (role_dir / "training-truth" / "semantic.npy").is_file()
        assert (role_dir / "training-truth" / "normal.npy").is_file()
        assert capture.visible_semantic_labels == ("house.wall", "robot")
    assert len(review_digests) == len(CameraRole) * 4 + 1
    assert (tmp_path / "robot-view-contact-sheet.png").is_file()


def test_attachment_calibration_uses_instantiated_robot_link_frames() -> None:
    robot = FakeRobot()
    cameras = {
        role: FakeCamera(*spec.resolution_px)
        for role, spec in zip(CameraRole, M9_ROBOT_MOUNTED_SENSOR_RIG.cameras)
    }

    calibrations = _attach_and_calibrate(
        robot,  # type: ignore[arg-type]
        cameras,  # type: ignore[arg-type]
        M9_ROBOT_MOUNTED_SENSOR_RIG,
    )

    assert calibrations[CameraRole.FRONT_DRIVE].robot_from_sensor_translation_m == (
        pytest.approx(0.445),
        0.0,
        pytest.approx(0.1),
    )
    assert all(camera.moved for camera in cameras.values())
    assert all(camera.attached_link is not None for camera in cameras.values())


def test_relative_sensor_pose_rotates_world_delta_into_robot_frame() -> None:
    half_turn = (2.0**-0.5, 0.0, 0.0, 2.0**-0.5)
    chassis = FakeLink("chassis", (1.0, 2.0, 3.0), half_turn)
    sensor = FakeLink("camera", (1.0, 3.0, 3.0), half_turn)

    translation, quaternion = _relative_sensor_pose(chassis, sensor)

    assert translation == (pytest.approx(1.0), pytest.approx(0.0), 0.0)
    assert quaternion == pytest.approx((0.5, 0.5, -0.5, -0.5))
