#!/usr/bin/env python3
"""Drive the robot manually in the integrated runtime-faithful O1--O9 scene."""

from __future__ import annotations

from argparse import ArgumentParser
from json import dumps
from math import hypot
from pathlib import Path

from robot_cleaner.contracts.control.commands import DriveVelocityCommand
from robot_cleaner.contracts.control.results import CommandResultStatus
from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.simulation.genesis.environment.final_runtime import (
    M8_FINAL_RUNTIME_REVISION,
    M8FinalRuntimeScene,
    load_m8_final_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from scripts.assets.asset_store import primary_checkout, repository_root
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    materialize_m8_final_scene_assets,
)
from scripts.robot.drive_genesis_robot import control_environment


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    add_m8_final_asset_arguments(parser)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=float, default=3.0)
    parser.add_argument(
        "--runtime-dir",
        type=Path,
        default=Path("artifacts/milestone-8/final-runtime-control"),
    )
    parser.add_argument(
        "--logs-path",
        type=Path,
        default=Path("logs/m8-final-runtime-control.jsonl"),
    )
    parser.add_argument(
        "--headless-smoke",
        action="store_true",
        help="build, reset, drive, stop and write a report without opening the viewer",
    )
    arguments = parser.parse_args()
    if arguments.seed < 0:
        parser.error("--seed must be non-negative")

    root = repository_root()
    primary = primary_checkout(root)
    configure_logging(primary / arguments.logs_path)
    print("Preparing locked O1--O9 scene assets...")
    assets = materialize_m8_final_scene_assets(arguments)
    print("Building the runtime-faithful O1--O9 Genesis scene...")
    loaded = load_m8_final_runtime_scene(
        arguments.seed,
        arguments.profile,
        arguments.frontage_grade_deg,
        arguments.runtime_dir / "stage",
        texture_catalog=assets.texture_catalog,
        o7_asset_root=assets.o7_asset_root,
        o8_asset_root=assets.o8_asset_root,
        show_viewer=not arguments.headless_smoke,
    )
    observation = loaded.environment.reset(arguments.seed)
    print(
        f"Runtime {M8_FINAL_RUNTIME_REVISION}; "
        f"spawn={loaded.spawn_candidate.candidate_id}; "
        f"rigid semantics={loaded.rigid_semantic_count}; "
        f"kinematic semantics={loaded.kinematic_semantic_count}; "
        f"settled pose={observation.chassis_position_m}"
    )
    if arguments.headless_smoke:
        _run_headless_smoke(loaded, arguments.runtime_dir)
        return
    control_environment(loaded.environment, seed=arguments.seed, headless=False)


def _run_headless_smoke(loaded: M8FinalRuntimeScene, runtime_dir: Path) -> None:
    """Prove bounded wheel motion and measured stop in the complete scene."""
    environment = loaded.environment
    try:
        initial = environment.observe()
        drive = environment.execute_drive(
            DriveVelocityCommand(
                sequence_id=1,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.08,
                angular_velocity_radps=0.0,
            )
        )
        environment.step(49)
        driven = environment.observe()
        stop = environment.execute_drive(
            DriveVelocityCommand(
                sequence_id=2,
                issued_at_s=environment.clock.now_s,
                linear_velocity_mps=0.0,
                angular_velocity_radps=0.0,
            )
        )
        environment.step(100)
        stopped = environment.observe()
        displacement_m = hypot(
            driven.chassis_position_m[0] - initial.chassis_position_m[0],
            driven.chassis_position_m[1] - initial.chassis_position_m[1],
        )
        stopped_speed_mps = hypot(*stopped.chassis_velocity[:2])
        if drive.status is not CommandResultStatus.SUCCEEDED or displacement_m <= 0.005:
            raise RuntimeError("M8_FINAL_RUNTIME_DRIVE_MOTION_MISSING")
        if (
            stop.status is not CommandResultStatus.SUCCEEDED
            or stopped_speed_mps >= 0.02
        ):
            raise RuntimeError("M8_FINAL_RUNTIME_MEASURED_STOP_MISSING")
        report = {
            "runtime_revision": M8_FINAL_RUNTIME_REVISION,
            "outcome": "PASSED",
            "spawn_candidate_id": loaded.spawn_candidate.candidate_id,
            "rigid_semantic_count": loaded.rigid_semantic_count,
            "kinematic_semantic_count": loaded.kinematic_semantic_count,
            "drive_displacement_m": displacement_m,
            "stopped_planar_speed_mps": stopped_speed_mps,
            "initial_observation": initial.model_dump(mode="json"),
            "driven_observation": driven.model_dump(mode="json"),
            "stopped_observation": stopped.model_dump(mode="json"),
            "claim_boundary": (
                "Developer-only integrated-scene reset, bounded drive and measured "
                "stop. Manual interaction, route execution, cleaning contact, policy "
                "behavior, M8 acceptance and M9 acceptance are not evaluated."
            ),
        }
        runtime_dir.mkdir(parents=True, exist_ok=True)
        report_path = runtime_dir / "headless-smoke.json"
        report_path.write_text(
            dumps(report, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
        print(report_path)
    finally:
        environment.close()
        release_genesis_runtime()


if __name__ == "__main__":
    main()
