"""TRACE-1 binding preserves complete residential OBS provenance."""

import pytest
from pydantic import ValidationError

from robot_cleaner.evaluation.features.job_records.trace import RawTrace
from robot_cleaner.policy.features.navigation.models import LocalizationEstimate
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
    ChannelState,
    MeasuredRobotSample,
    PolicyObservationChannel,
    PolicyObservationIdentity,
    PolicyObservation,
)
from robot_cleaner.shared.geometry.primitives.primitives import Point2D
from robot_cleaner.simulation.infrastructure.bindings.trace_binding import (
    policy_observation_episode_trace,
)


def _measurement(sequence_id: int, time_s: float) -> PolicyObservation:
    missing = PolicyObservationChannel(channel_state=ChannelState.MISSING)
    return PolicyObservation(
        identity=PolicyObservationIdentity(
            scene_configuration_digest="a" * 64,
            openusd_stage_inventory_digest="b" * 64,
            sidecar_inventory_digest="c" * 64,
            runtime_mapping_revision="m9-load1-residential-runtime-mapping-v1",
            runtime_mapping_digest="d" * 64,
            sensor_rig_revision="m9-sensor-rig-development-v1",
            scene_id="residential:fixture",
            sequence_id=sequence_id,
            simulation_time_s=time_s,
        ),
        calibration=CameraCalibration(
            sensor_id="camera.front",
            sensor_frame_id="robot.camera.front",
            robot_frame_id="robot.base",
            job_site_frame_id="job_site.local",
            width_px=640,
            height_px=480,
            focal_length_px=(500.0, 500.0),
            principal_point_px=(319.5, 239.5),
            robot_from_sensor_translation_m=(0.2, 0.0, 0.4),
            robot_from_sensor_quaternion_wxyz=(1.0, 0.0, 0.0, 0.0),
        ),
        localization=LocalizationEstimate(
            position=Point2D(x_m=1.0, y_m=2.0),
            confidence=0.75,
            observed_at_s=time_s,
        ),
        measured_robot_run_state=MeasuredRobotSample(
            linear_velocity_mps=(0.0, 0.0, 0.0),
            angular_velocity_radps=(0.0, 0.0, 0.0),
            joint_positions={},
            contacts={},
        ),
        rgb=missing,
        depth=missing,
        semantic=missing,
        normal=missing,
    )


def test_trace_records_retain_complete_observation_identity_and_aligned_actions() -> (
    None
):
    first = policy_observation_episode_trace(
        _measurement(1, 0.1),
        policy_observation_reference="artifact:observation:1",
        actuator_command_reference="artifact:command:1",
        actuator_command_result_reference="artifact:result:1",
    )
    second = policy_observation_episode_trace(
        _measurement(2, 0.2),
        policy_observation_reference="artifact:observation:2",
        faults_reference="artifact:faults:2",
    )
    trace = RawTrace(trace_id="residential-development", records=(first, second))

    assert trace.records[0].identity.runtime_mapping_digest == "d" * 64
    assert trace.records[0].identity.openusd_stage_inventory_digest == "b" * 64
    assert trace.records[0].identity.sensor_frame_id == "robot.camera.front"
    assert trace.records[1].faults_reference == "artifact:faults:2"
    assert len(trace.digest) == 64


def test_trace_rejects_runtime_mapping_change_inside_episode() -> None:
    first_observation = _measurement(1, 0.1)
    second_observation = _measurement(2, 0.2).model_copy(
        update={
            "identity": _measurement(2, 0.2).identity.model_copy(
                update={"runtime_mapping_digest": "e" * 64}
            )
        }
    )
    first = policy_observation_episode_trace(
        first_observation,
        policy_observation_reference="artifact:observation:1",
    )
    second = policy_observation_episode_trace(
        second_observation,
        policy_observation_reference="artifact:observation:2",
    )

    with pytest.raises(ValidationError, match="TRACE_IDENTITY_MISMATCH"):
        RawTrace(trace_id="residential-development", records=(first, second))
