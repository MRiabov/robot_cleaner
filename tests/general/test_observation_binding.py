"""OBS-1 binding from measured runtime state to the policy-safe view."""

from robot_cleaner.domain.navigation import LocalizationEstimate, Point2D
from robot_cleaner.domain.policy_observation import CameraCalibration
from robot_cleaner.simulation.brush import BrushCapabilityMode
from robot_cleaner.simulation.contracts import (
    ActuatorId,
    SensorId,
    SimulationObservation,
)
from robot_cleaner.simulation.observation_binding import (
    ObservationBindingContext,
    ObservationChannels,
    bind_policy_observation,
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
    assert payload["rgb"]["state"] == "MISSING"
    assert "chassis_position_m" not in str(payload)
    assert "chassis_quaternion_wxyz" not in str(payload)
    assert "joint_limits" not in str(payload)
    assert "water_enabled" not in str(payload)
