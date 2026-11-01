"""OBS-1 policy-visible schema and isolation requirements."""

import pytest
from pydantic import ValidationError

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotSample,
    PolicyObservation,
    PolicyObservationChannel,
    PolicyObservationIdentity,
    SensorCaptureStatus,
    SensorChannelCapture,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D


def _measurement() -> PolicyObservation:
    identity = PolicyObservationIdentity(
        scene_configuration_digest="a" * 64,
        openusd_stage_inventory_digest="b" * 64,
        sidecar_inventory_digest="c" * 64,
        runtime_mapping_revision="m9-load-fixture-v1",
        runtime_mapping_digest="d" * 64,
        sensor_rig_revision="m9-obs-fixture-v1",
        scene_id="m8.fixture.p2",
        sequence_id=3,
        simulation_time_s=1.0,
    )
    calibration = CameraCalibration(
        sensor_id="camera.front",
        sensor_frame_id="robot.camera.front",
        robot_frame_id="robot.base",
        job_site_frame_id="job_site.local",
        width_px=640,
        height_px=480,
        focal_length_px=(500.0, 500.0),
        principal_point_px=(320.0, 240.0),
        robot_from_sensor_translation_m=(0.1, 0.0, 0.2),
        robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
    )
    available = PolicyObservationChannel(
        channel_state=ChannelState.AVAILABLE,
        reference="fixture://rgb/3",
        captured_at_s=1.0,
    )
    unsupported = PolicyObservationChannel(channel_state=ChannelState.UNSUPPORTED)
    return PolicyObservation(
        identity=identity,
        calibration=calibration,
        localization=LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0), confidence=0.8, observed_at_s=0.9
        ),
        measured_robot_run_state=MeasuredRobotSample(
            linear_velocity_mps=(0.0, 0.0, 0.0),
            angular_velocity_radps=(0.0, 0.0, 0.0),
            joint_positions={"mast.yaw": 0.1},
            contacts={"stabilizer.left.contact": False},
        ),
        rgb=available,
        depth=unsupported,
        semantic=unsupported,
        normal=unsupported,
    )


def test_policy_observation_serializes_calibrated_fixture_channels_only() -> None:
    document = _measurement().model_dump(mode="json")
    assert document["schema_revision"] == "m9-policy-observation-v2"
    assert document["rgb"]["reference"] == "fixture://rgb/3"
    assert document["depth"] == {
        "channel_state": "UNSUPPORTED",
        "reference": None,
        "captured_at_s": None,
        "reason_code": None,
    }
    forbidden = {
        "chassis_position_m",
        "spawn",
        "task",
        "target",
        "route",
        "outcome",
        "cross_product",
    }
    assert not forbidden & set(str(document).lower().replace("_", " ").split())


def test_policy_observation_rejects_truth_injection_and_invalid_channel_payload() -> (
    None
):
    document = _measurement().model_dump()
    document["exact_simulator_pose"] = [0.0, 0.0, 0.0]
    with pytest.raises(ValidationError):
        PolicyObservation.model_validate(document)
    with pytest.raises(ValidationError, match="unavailable channel"):
        PolicyObservationChannel(
            channel_state=ChannelState.OCCLUDED, reference="forbidden"
        )
    with pytest.raises(ValidationError, match="structured reason"):
        PolicyObservationChannel(channel_state=ChannelState.FAILED)
    with pytest.raises(ValidationError, match="structured reason"):
        SensorChannelCapture(status=SensorCaptureStatus.FAILED)


def test_policy_observation_rejects_cross_frame_or_future_localization() -> None:
    document = _measurement().model_dump()
    document["localization"]["frame_id"] = "wrong.frame"
    with pytest.raises(ValidationError, match="frame"):
        PolicyObservation.model_validate(document)
    document = _measurement().model_dump()
    document["localization"]["observed_at_s"] = 1.1
    with pytest.raises(ValidationError, match="after the policy observation time"):
        PolicyObservation.model_validate(document)


def test_policy_observation_rejects_mixed_time_available_channels() -> None:
    document = _measurement().model_dump()
    document["depth"] = {
        "channel_state": ChannelState.AVAILABLE,
        "reference": "fixture://depth/3",
        "captured_at_s": 0.9,
    }
    with pytest.raises(ValidationError, match="not synchronized"):
        PolicyObservation.model_validate(document)
