#!/usr/bin/env python3
"""Capture one bounded controller-backed robot sensor sequence."""

from __future__ import annotations

import argparse
from pathlib import Path

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
)
from robot_cleaner.simulation.genesis.environment.controller_sensor_capture import (
    capture_controller_sensor_sequence,
)
from robot_cleaner.simulation.genesis.environment.loading import (
    bind_loaded_residential_runtime,
    load_registered_residential_scene_artifacts,
)
from robot_cleaner.simulation.genesis.environment.sensor_capture import (
    M9_ROBOT_MOUNTED_SENSOR_RIG,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.infrastructure.bindings.sensor_sequence import (
    ControllerCaptureAction,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    source = load_residential_registration_manifest(arguments.registration)
    loaded = load_registered_residential_scene_artifacts(
        arguments.registration,
        source.registration.default_spawn_candidate_id,
        sensor_rig=M9_ROBOT_MOUNTED_SENSOR_RIG,
    )
    simulator_backend = bind_loaded_residential_runtime(loaded)
    try:
        initial_time_s = simulator_backend.observe().simulation_time_s
        actions = (
            ControllerCaptureAction(
                actuator_command=DriveVelocityActuatorCommand(
                    sequence_id=1,
                    issued_at_s=initial_time_s,
                    linear_velocity_mps=0.08,
                    angular_velocity_radps=0.0,
                ),
                post_actuator_command_steps=49,
            ),
            ControllerCaptureAction(
                actuator_command=DriveVelocityActuatorCommand(
                    sequence_id=2,
                    issued_at_s=initial_time_s + 0.50,
                    linear_velocity_mps=0.0,
                    angular_velocity_radps=0.0,
                ),
                post_actuator_command_steps=99,
            ),
            ControllerCaptureAction(
                actuator_command=MastPositionActuatorCommand(
                    sequence_id=3,
                    issued_at_s=initial_time_s + 1.50,
                    yaw_rad=0.08,
                    elevation_rad=0.08,
                    extension_m=0.05,
                ),
                post_actuator_command_steps=1,
            ),
        )
        manifest = capture_controller_sensor_sequence(
            loaded,
            simulator_backend,
            M9_ROBOT_MOUNTED_SENSOR_RIG,
            actions,
            arguments.output_dir,
        )
        print(manifest)
    finally:
        simulator_backend.close()
        release_genesis_runtime()


if __name__ == "__main__":
    main()
