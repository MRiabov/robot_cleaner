#!/usr/bin/env python3
"""Run bounded controller-backed motion in an admitted M9 residential scene."""

from __future__ import annotations

import argparse
import json
from math import hypot
from pathlib import Path

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResultStatus,
)
from robot_cleaner.simulation.genesis.environment.loading import (
    bind_loaded_residential_runtime,
    load_registered_residential_scene_artifacts,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.models import ActuatorId
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)

_DRIVE_LINEAR_VELOCITY_MPS = 0.08
_DRIVE_STEPS = 50
_STOP_SETTLE_STEPS = 100
_MAST_YAW_RAD = 0.08
_MAST_ELEVATION_RAD = 0.08
_MAST_EXTENSION_M = 0.05


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    arguments = parser.parse_args()
    source = load_residential_registration_manifest(arguments.registration)
    loaded = load_registered_residential_scene_artifacts(
        arguments.registration,
        source.registration.default_spawn_candidate_id,
    )
    simulator_backend = bind_loaded_residential_runtime(loaded)
    try:
        initial = simulator_backend.reset(loaded.seed)
        initial_planar_speed_mps = hypot(*initial.chassis_velocity[:2])
        initial_angular_speed_rad_s = hypot(*initial.chassis_velocity[3:])
        if initial_planar_speed_mps > 0.02:
            failure = f"LOAD_RESET_PLANAR_SPEED_EXCEEDED:{initial_planar_speed_mps:.9f}"
            _write_reset_failure_report(
                arguments.report,
                scene_artifacts_digest=source.registration.artifacts.digest,
                runtime_mapping_digest=loaded.runtime_mapping_digest,
                initial=initial.model_dump(mode="json"),
                initial_planar_speed_mps=initial_planar_speed_mps,
                initial_angular_speed_rad_s=initial_angular_speed_rad_s,
                failure=failure,
            )
            raise RuntimeError(failure)
        if initial_angular_speed_rad_s > 0.05:
            failure = (
                f"LOAD_RESET_ANGULAR_SPEED_EXCEEDED:{initial_angular_speed_rad_s:.9f}"
            )
            _write_reset_failure_report(
                arguments.report,
                scene_artifacts_digest=source.registration.artifacts.digest,
                runtime_mapping_digest=loaded.runtime_mapping_digest,
                initial=initial.model_dump(mode="json"),
                initial_planar_speed_mps=initial_planar_speed_mps,
                initial_angular_speed_rad_s=initial_angular_speed_rad_s,
                failure=failure,
            )
            raise RuntimeError(failure)
        drive = simulator_backend.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=1,
                issued_at_s=simulator_backend.clock.now_s,
                linear_velocity_mps=_DRIVE_LINEAR_VELOCITY_MPS,
                angular_velocity_radps=0.0,
            )
        )
        simulator_backend.step(_DRIVE_STEPS - 1)
        driven = simulator_backend.observe()
        stop = simulator_backend.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=2,
                issued_at_s=simulator_backend.clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        simulator_backend.step(_STOP_SETTLE_STEPS)
        stopped = simulator_backend.observe()
        mast = simulator_backend.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=3,
                issued_at_s=simulator_backend.clock.now_s,
                yaw_rad=_MAST_YAW_RAD,
                elevation_rad=_MAST_ELEVATION_RAD,
                extension_m=_MAST_EXTENSION_M,
            )
        )
        final = simulator_backend.observe()
        displacement_m = hypot(
            driven.chassis_position_m[0] - initial.chassis_position_m[0],
            driven.chassis_position_m[1] - initial.chassis_position_m[1],
        )
        if (
            drive.status is not ActuatorCommandResultStatus.SUCCEEDED
            or displacement_m <= 0.005
        ):
            raise RuntimeError(
                "LOAD_DRIVE_MEASURED_MOTION_MISSING:"
                f"{drive.status}:{drive.failure_reason}:{displacement_m:.9f}"
            )
        if stop.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError("LOAD_DRIVE_STOP_FAILED")
        stopped_planar_speed_mps = hypot(*stopped.chassis_velocity[:2])
        if stopped_planar_speed_mps >= 0.02:
            raise RuntimeError(
                f"LOAD_DRIVE_MEASURED_STOP_MISSING:{stopped_planar_speed_mps:.9f}"
            )
        if simulator_backend.desired_wheel_targets_rad_s != (0.0, 0.0, 0.0, 0.0):
            raise RuntimeError("LOAD_DRIVE_TARGETS_NOT_HALTED")
        if mast.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(f"LOAD_MAST_SMOKE_FAILED:{mast.failure_reason}")
        measured_targets: dict[ActuatorId, float] = {
            ActuatorId.MAST_YAW: _MAST_YAW_RAD,
            ActuatorId.MAST_ELEVATION: _MAST_ELEVATION_RAD,
            ActuatorId.MAST_EXTENSION: _MAST_EXTENSION_M,
        }
        for semantic_id, target in measured_targets.items():
            if abs(final.joint_positions[semantic_id] - target) > 0.015:
                raise RuntimeError(f"LOAD_MAST_MEASURED_TARGET_MISMATCH:{semantic_id}")
        report = {
            "report_revision": "m9-load1b-controller-smoke-v1",
            "outcome": "PASSED",
            "claim_limits": "BOUNDED_CONTROLLER_MOTION_ONLY",
            "scene_artifacts_digest": source.registration.artifacts.digest,
            "runtime_mapping_digest": loaded.runtime_mapping_digest,
            "drive_controller_revision": simulator_backend.drive_controller_revision,
            "articulation_controller_revision": (
                simulator_backend.articulation_controller_revision
            ),
            "elastic_mast_revision": simulator_backend.elastic_mast_revision,
            "drive_actuator_command": {
                "linear_velocity_mps": _DRIVE_LINEAR_VELOCITY_MPS,
                "steps": _DRIVE_STEPS,
            },
            "initial_planar_speed_mps": initial_planar_speed_mps,
            "initial_angular_speed_rad_s": initial_angular_speed_rad_s,
            "drive_displacement_m": displacement_m,
            "stopped_planar_speed_mps": stopped_planar_speed_mps,
            "mast_targets": measured_targets,
            "initial_runtime_snapshot": initial.model_dump(mode="json"),
            "driven_runtime_snapshot": driven.model_dump(mode="json"),
            "stopped_runtime_snapshot": stopped.model_dump(mode="json"),
            "final_runtime_snapshot": final.model_dump(mode="json"),
            "faults": [
                fault.model_dump(mode="json") for fault in simulator_backend.faults
            ],
            "not_evaluated": [
                "route execution",
                "cleaning contact",
                "sensor observations",
                "policy behavior",
                "M8 or M9 acceptance",
            ],
        }
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        arguments.report.write_text(
            json.dumps(report, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
        print(arguments.report)
    finally:
        simulator_backend.close()
        release_genesis_runtime()


def _write_reset_failure_report(
    path: Path,
    *,
    scene_artifacts_digest: str,
    runtime_mapping_digest: str,
    initial: dict[str, object],
    initial_planar_speed_mps: float,
    initial_angular_speed_rad_s: float,
    failure: str,
) -> None:
    report = {
        "report_revision": "m9-load1b-controller-smoke-v1",
        "outcome": "FAILED",
        "claim_limits": "BOUNDED_CONTROLLER_MOTION_ONLY",
        "scene_artifacts_digest": scene_artifacts_digest,
        "runtime_mapping_digest": runtime_mapping_digest,
        "failure_reason": failure,
        "initial_planar_speed_mps": initial_planar_speed_mps,
        "initial_angular_speed_rad_s": initial_angular_speed_rad_s,
        "reset_thresholds": {
            "maximum_planar_speed_mps": 0.02,
            "maximum_angular_speed_rad_s": 0.05,
            "settle_time_s": 1.5,
        },
        "initial_runtime_snapshot": initial,
        "not_evaluated": [
            "drive controller motion",
            "mast controller motion",
            "route execution",
            "cleaning contact",
            "sensor observations",
            "policy behavior",
            "M8 or M9 acceptance",
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
