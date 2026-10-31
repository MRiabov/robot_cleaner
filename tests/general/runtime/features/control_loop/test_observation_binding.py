"""OBS-1 binding from measured runtime state to the policy-safe view."""

import pytest
from pydantic import ValidationError

from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    ObservationChannelReason,
    ObservationIdentity,
    SensorCaptureStatus,
    SensorChannelCapture,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.infrastructure.bindings.observation_binding import (
    ObservationBindingContext,
    ObservationChannels,
    PolicySensorFrame,
    bind_policy_observation,
    bind_synchronized_policy_observation,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SensorId,
    SimulationObservation,
)


def _context() -> ObservationBindingContext:
    return ObservationBindingContext(
        environment_configuration_digest="a" * 64,
        stage_inventory_digest="b" * 64,
        sidecar_inventory_digest="c" * 64,
        runtime_mapping_revision="m9-load1-residential-runtime-mapping-v1",
        runtime_mapping_digest="d" * 64,
        sensor_rig_revision="m9-sensor-rig-development-v1",
        scene_id="residential:fixture",
        calibration=CameraCalibration(
            sensor_id="camera.front",
            sensor_frame_id="robot.camera.front",
            robot_frame_id="robot.base",
            site_frame_id="site.local",
            width_px=640,
            height_px=480,
            focal_length_px=(500.0, 500.0),
            principal_point_px=(319.5, 239.5),
            robot_from_sensor_translation_m=(0.2, 0.0, 0.4),
            robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        ),
    )


def _runtime() -> SimulationObservation:
    return SimulationObservation(
        sequence_id=7,
        simulation_time_s=1.25,
        chassis_position_m=(12.0, -4.0, 0.7),
        chassis_quaternion_wxyz=(0.9, 0.1, 0.2, 0.3),
        chassis_velocity=(0.1, 0.2, 0.3, 0.01, 0.02, 0.03),
        joint_positions={ActuatorId.MAST_YAW: 0.15},
        joint_limits={ActuatorId.MAST_YAW: (-0.7, 0.7)},
        contacts={SensorId.STABILIZER_LEFT_CONTACT: True},
        water_enabled=False,
        brush_capability_mode=BrushCapabilityMode.VISUAL_ONLY,
    )


def test_binding_carries_exact_source_mapping_and_measured_state_without_pose() -> None:
    observation = bind_policy_observation(
        _context(),
        _runtime(),
        LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0),
            confidence=0.75,
            observed_at_s=1.2,
        ),
        ObservationChannels.missing(),
    )

    payload = observation.model_dump(mode="json")
    assert payload["schema_revision"] == "m9-policy-observation-v2"
    assert payload["identity"] == {
        "environment_configuration_digest": "a" * 64,
        "stage_inventory_digest": "b" * 64,
        "sidecar_inventory_digest": "c" * 64,
        "runtime_mapping_revision": "m9-load1-residential-runtime-mapping-v1",
        "runtime_mapping_digest": "d" * 64,
        "sensor_rig_revision": "m9-sensor-rig-development-v1",
        "scene_id": "residential:fixture",
        "sequence_id": 7,
        "simulation_time_s": 1.25,
    }
    assert payload["measured_robot_state"] == {
        "linear_velocity_mps": [0.1, 0.2, 0.3],
        "angular_velocity_radps": [0.01, 0.02, 0.03],
        "joint_positions": {"mast.yaw": 0.15},
        "contacts": {"stabilizer.left.contact": True},
    }
    assert payload["rgb"]["channel_state"] == "MISSING"
    assert "chassis_position_m" not in str(payload)
    assert "chassis_quaternion_wxyz" not in str(payload)
    assert "joint_limits" not in str(payload)
    assert "water_enabled" not in str(payload)


def _available(reference: str, captured_at_s: float) -> SensorChannelCapture:
    return SensorChannelCapture(
        status=SensorCaptureStatus.AVAILABLE,
        reference=reference,
        captured_at_s=captured_at_s,
    )


def _sensor_frame(channels: ObservationChannels) -> PolicySensorFrame:
    context = _context()
    runtime = _runtime()
    return PolicySensorFrame(
        identity=ObservationIdentity(
            environment_configuration_digest=(context.environment_configuration_digest),
            stage_inventory_digest=context.stage_inventory_digest,
            sidecar_inventory_digest=context.sidecar_inventory_digest,
            runtime_mapping_revision=context.runtime_mapping_revision,
            runtime_mapping_digest=context.runtime_mapping_digest,
            sensor_rig_revision=context.sensor_rig_revision,
            scene_id=context.scene_id,
            sequence_id=runtime.sequence_id,
            simulation_time_s=runtime.simulation_time_s,
        ),
        calibration=context.calibration,
        channels=channels,
    )


def test_capture_results_preserve_every_failure_state_and_derive_staleness() -> None:
    channels = ObservationChannels.from_capture_results(
        observation_time_s=1.25,
        rgb=_available("artifact:rgb:7", 1.25),
        depth=_available("artifact:depth:6", 1.2),
        semantic=SensorChannelCapture(
            status=SensorCaptureStatus.OCCLUDED,
            reason_code=ObservationChannelReason.VIEW_OCCLUDED,
        ),
        normal=SensorChannelCapture(
            status=SensorCaptureStatus.FAILED,
            reason_code=ObservationChannelReason.CAPTURE_FAILED,
        ),
    )

    assert channels.rgb.channel_state is ChannelState.AVAILABLE
    assert channels.depth.channel_state is ChannelState.STALE
    assert channels.depth.reference is None
    assert channels.depth.captured_at_s is None
    assert channels.depth.reason_code is ObservationChannelReason.CAPTURE_STALE
    assert channels.semantic.channel_state is ChannelState.OCCLUDED
    assert channels.semantic.reason_code is ObservationChannelReason.VIEW_OCCLUDED
    assert channels.normal.channel_state is ChannelState.FAILED
    assert channels.normal.reason_code is ObservationChannelReason.CAPTURE_FAILED


def test_capture_results_distinguish_missing_unsupported_and_future() -> None:
    channels = ObservationChannels.from_capture_results(
        observation_time_s=1.25,
        rgb=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
        depth=SensorChannelCapture(status=SensorCaptureStatus.UNSUPPORTED),
        semantic=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
        normal=SensorChannelCapture(status=SensorCaptureStatus.UNSUPPORTED),
    )
    assert channels.rgb.channel_state is ChannelState.MISSING
    assert channels.depth.channel_state is ChannelState.UNSUPPORTED

    with pytest.raises(ValueError, match="CAPTURE_FROM_FUTURE"):
        ObservationChannels.from_capture_results(
            observation_time_s=1.25,
            rgb=_available("artifact:rgb:future", 1.3),
            depth=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
            semantic=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
            normal=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
        )


def test_synchronized_sensor_frame_binds_exact_runtime_state_without_pose() -> None:
    channels = ObservationChannels.from_capture_results(
        observation_time_s=1.25,
        rgb=_available("artifact:rgb:7", 1.25),
        depth=_available("artifact:depth:7", 1.25),
        semantic=SensorChannelCapture(status=SensorCaptureStatus.UNSUPPORTED),
        normal=SensorChannelCapture(status=SensorCaptureStatus.UNSUPPORTED),
    )
    observation = bind_synchronized_policy_observation(
        _context(),
        _runtime(),
        LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0),
            confidence=0.75,
            observed_at_s=1.25,
        ),
        _sensor_frame(channels),
    )

    payload = observation.model_dump(mode="json")
    assert payload["rgb"]["reference"] == "artifact:rgb:7"
    assert payload["depth"]["reference"] == "artifact:depth:7"
    assert payload["semantic"]["channel_state"] == "UNSUPPORTED"
    assert payload["normal"]["channel_state"] == "UNSUPPORTED"
    assert payload["measured_robot_state"]["joint_positions"] == {"mast.yaw": 0.15}
    assert "chassis_position_m" not in str(payload)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    (
        ("sequence_id", 8, "IDENTITY_MISMATCH"),
        ("simulation_time_s", 1.3, "IDENTITY_MISMATCH"),
        ("scene_id", "residential:other", "IDENTITY_MISMATCH"),
    ),
)
def test_synchronized_sensor_frame_rejects_identity_disagreement(
    field: str,
    value: int | float | str,
    reason: str,
) -> None:
    frame = _sensor_frame(ObservationChannels.missing())
    mismatched = frame.model_copy(
        update={"identity": frame.identity.model_copy(update={field: value})}
    )
    with pytest.raises(ValueError, match=reason):
        bind_synchronized_policy_observation(
            _context(),
            _runtime(),
            LocalizationEstimate(
                position=Point2D(x_m=1.0, y_m=2.0),
                confidence=0.75,
                observed_at_s=1.25,
            ),
            mismatched,
        )


def test_sensor_frame_rejects_unsynchronized_available_channel() -> None:
    channels = ObservationChannels(
        rgb=ObservationChannels.from_capture_results(
            observation_time_s=1.2,
            rgb=_available("artifact:rgb:6", 1.2),
            depth=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
            semantic=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
            normal=SensorChannelCapture(status=SensorCaptureStatus.MISSING),
        ).rgb,
        depth=ObservationChannels.missing().depth,
        semantic=ObservationChannels.missing().semantic,
        normal=ObservationChannels.missing().normal,
    )
    with pytest.raises(ValidationError, match="CHANNEL_TIME_MISMATCH"):
        _sensor_frame(channels)


def test_synchronized_sensor_frame_rejects_calibration_disagreement() -> None:
    frame = _sensor_frame(ObservationChannels.missing())
    mismatched = frame.model_copy(
        update={
            "calibration": frame.calibration.model_copy(
                update={"sensor_frame_id": "camera.other.optical"}
            )
        }
    )
    with pytest.raises(ValueError, match="CALIBRATION_MISMATCH"):
        bind_synchronized_policy_observation(
            _context(),
            _runtime(),
            LocalizationEstimate(
                position=Point2D(x_m=1.0, y_m=2.0),
                confidence=0.75,
                observed_at_s=1.25,
            ),
            mismatched,
        )
