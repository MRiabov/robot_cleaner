#!/usr/bin/env python3
"""Run bounded controller-backed motion in an admitted M9 residential scene."""

from __future__ import annotations

import argparse
import json
from math import hypot
from pathlib import Path

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityCommand,
    MastPositionCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    CommandResultStatus,
)
from robot_cleaner.simulation.genesis.environment.loading import (
    bind_loaded_residential_runtime,
    load_registered_residential_bundle,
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
    loaded = load_registered_residential_bundle(
        arguments.registration,
        source.registration.default_spawn_candidate_id,
    )
    environment = bind_loaded_residential_runtime(loaded)
    try:
        initial = environment.reset(loaded.seed)
        initial_planar_speed_mps = hypot(*initial.chassis_velocity[:2])
        initial_angular_speed_rad_s = hypot(*initial.chassis_velocity[3:])
        if initial_planar_speed_mps > 0.02:
            failure = f"LOAD_RESET_PLANAR_SPEED_EXCEEDED:{initial_planar_speed_mps:.9f}"
            _write_reset_failure_report(
                arguments.report,
                artifact_bundle_digest=source.registration.artifacts.digest,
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
                artifact_bundle_digest=source.registration.artifacts.digest,
                runtime_mapping_digest=loaded.runtime_mapping_digest,
                initial=initial.model_dump(mode="json"),
                initial_planar_speed_mps=initial_planar_speed_mps,
                initial_angular_speed_rad_s=initial_angular_speed_rad_s,
                failure=failure,
            )
            raise RuntimeError(failure)
        drive = environment.execute_drive(
            DriveVelocityCommand(
                sequence_id=1,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=_DRIVE_LINEAR_VELOCITY_MPS,
                angular_velocity_radps=0.0,
            )
        )
        environment.step(_DRIVE_STEPS - 1)
        driven = environment.observe()
        stop = environment.execute_drive(
            DriveVelocityCommand(
                sequence_id=2,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        environment.step(_STOP_SETTLE_STEPS)
        stopped = environment.observe()
        mast = environment.execute_mast(
            MastPositionCommand(
                sequence_id=3,
                issued_at_s=environment.clock.now_s,
                yaw_rad=_MAST_YAW_RAD,
                elevation_rad=_MAST_ELEVATION_RAD,
                extension_m=_MAST_EXTENSION_M,
            )
        )
        final = environment.observe()
        displacement_m = hypot(
            driven.chassis_position_m[0] - initial.chassis_position_m[0],
            driven.chassis_position_m[1] - initial.chassis_position_m[1],
        )
        if drive.status is not CommandResultStatus.SUCCEEDED or displacement_m <= 0.005:
            raise RuntimeError(
                "LOAD_DRIVE_MEASURED_MOTION_MISSING:"
                f"{drive.status}:{drive.failure_reason}:{displacement_m:.9f}"
            )
        if stop.status is not CommandResultStatus.SUCCEEDED:
            raise RuntimeError("LOAD_DRIVE_STOP_FAILED")
        stopped_planar_speed_mps = hypot(*stopped.chassis_velocity[:2])
        if stopped_planar_speed_mps >= 0.02:
            raise RuntimeError(
                f"LOAD_DRIVE_MEASURED_STOP_MISSING:{stopped_planar_speed_mps:.9f}"
            )
        if environment.desired_wheel_targets_rad_s != (0.0, 0.0, 0.0, 0.0):
            raise RuntimeError("LOAD_DRIVE_TARGETS_NOT_HALTED")
        if mast.status is not CommandResultStatus.SUCCEEDED:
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
            "claim_boundary": "BOUNDED_CONTROLLER_MOTION_ONLY",
            "artifact_bundle_digest": source.registration.artifacts.digest,
            "runtime_mapping_digest": loaded.runtime_mapping_digest,
            "drive_controller_revision": environment.drive_controller_revision,
            "articulation_controller_revision": (
                environment.articulation_controller_revision
            ),
            "elastic_mast_revision": environment.elastic_mast_revision,
            "drive_command": {
                "linear_velocity_mps": _DRIVE_LINEAR_VELOCITY_MPS,
                "steps": _DRIVE_STEPS,
            },
            "initial_planar_speed_mps": initial_planar_speed_mps,
            "initial_angular_speed_rad_s": initial_angular_speed_rad_s,
            "drive_displacement_m": displacement_m,
            "stopped_planar_speed_mps": stopped_planar_speed_mps,
            "mast_targets": measured_targets,
            "initial_observation": initial.model_dump(mode="json"),
            "driven_observation": driven.model_dump(mode="json"),
            "stopped_observation": stopped.model_dump(mode="json"),
            "final_observation": final.model_dump(mode="json"),
            "faults": [fault.model_dump(mode="json") for fault in environment.faults],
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
        environment.close()
        release_genesis_runtime()


def _write_reset_failure_report(
    path: Path,
    *,
    artifact_bundle_digest: str,
    runtime_mapping_digest: str,
    initial: dict[str, object],
    initial_planar_speed_mps: float,
    initial_angular_speed_rad_s: float,
    failure: str,
) -> None:
    report = {
        "report_revision": "m9-load1b-controller-smoke-v1",
        "outcome": "FAILED",
        "claim_boundary": "BOUNDED_CONTROLLER_MOTION_ONLY",
        "artifact_bundle_digest": artifact_bundle_digest,
        "runtime_mapping_digest": runtime_mapping_digest,
        "failure_reason": failure,
        "initial_planar_speed_mps": initial_planar_speed_mps,
        "initial_angular_speed_rad_s": initial_angular_speed_rad_s,
        "reset_thresholds": {
            "maximum_planar_speed_mps": 0.02,
            "maximum_angular_speed_rad_s": 0.05,
            "settle_time_s": 1.5,
        },
        "initial_observation": initial,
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
