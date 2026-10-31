"""OBS-1 policy-visible schema and isolation requirements."""

import pytest
from pydantic import ValidationError

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotState,
    ObservationChannel,
    ObservationIdentity,
    PolicyObservation,
    SensorCaptureStatus,
    SensorChannelCapture,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D


def _observation() -> PolicyObservation:
    identity = ObservationIdentity(
        environment_configuration_digest="a" * 64,
        stage_inventory_digest="b" * 64,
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
        site_frame_id="site.local",
        width_px=640,
        height_px=480,
        focal_length_px=(500.0, 500.0),
        principal_point_px=(320.0, 240.0),
        robot_from_sensor_translation_m=(0.1, 0.0, 0.2),
        robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
    )
    available = ObservationChannel(
        channel_state=ChannelState.AVAILABLE,
        reference="fixture://rgb/3",
        captured_at_s=1.0,
    )
    unsupported = ObservationChannel(channel_state=ChannelState.UNSUPPORTED)
    return PolicyObservation(
        identity=identity,
        calibration=calibration,
        localization=LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0), confidence=0.8, observed_at_s=0.9
        ),
        measured_robot_state=MeasuredRobotState(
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
    payload = _observation().model_dump(mode="json")
    assert payload["schema_revision"] == "m9-policy-observation-v2"
    assert payload["rgb"]["reference"] == "fixture://rgb/3"
    assert payload["depth"] == {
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
        "denominator",
    }
    assert not forbidden & set(str(payload).lower().replace("_", " ").split())


def test_policy_observation_rejects_truth_injection_and_invalid_channel_payload() -> (
    None
):
    payload = _observation().model_dump()
    payload["exact_simulator_pose"] = [0.0, 0.0, 0.0]
    with pytest.raises(ValidationError):
        PolicyObservation.model_validate(payload)
    with pytest.raises(ValidationError, match="unavailable channel"):
        ObservationChannel(channel_state=ChannelState.OCCLUDED, reference="forbidden")
    with pytest.raises(ValidationError, match="structured reason"):
        ObservationChannel(channel_state=ChannelState.FAILED)
    with pytest.raises(ValidationError, match="structured reason"):
        SensorChannelCapture(status=SensorCaptureStatus.FAILED)


def test_policy_observation_rejects_cross_frame_or_future_localization() -> None:
    payload = _observation().model_dump()
    payload["localization"]["frame_id"] = "wrong.frame"
    with pytest.raises(ValidationError, match="frame"):
        PolicyObservation.model_validate(payload)
    payload = _observation().model_dump()
    payload["localization"]["observed_at_s"] = 1.1
    with pytest.raises(ValidationError, match="after observation"):
        PolicyObservation.model_validate(payload)


def test_policy_observation_rejects_mixed_time_available_channels() -> None:
    payload = _observation().model_dump()
    payload["depth"] = {
        "channel_state": ChannelState.AVAILABLE,
        "reference": "fixture://depth/3",
        "captured_at_s": 0.9,
    }
    with pytest.raises(ValidationError, match="not synchronized"):
        PolicyObservation.model_validate(payload)
