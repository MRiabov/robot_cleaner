#!/usr/bin/env python3
"""Drive the robot manually in the integrated runtime-faithful O1--O9 scene."""

from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass
from json import dumps
from math import hypot
from pathlib import Path

from robot_cleaner.contracts.control.commands import DriveVelocityCommand
from robot_cleaner.contracts.control.results import CommandResultStatus
from robot_cleaner.runtime.telemetry.events import configure_logging
from robot_cleaner.simulation.environment.contracts import SimulationObservation
from robot_cleaner.simulation.genesis.environment.final_runtime import (
    M8_FINAL_RUNTIME_REVISION,
    M8FinalRuntimeScene,
    load_m8_final_runtime_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from scripts.assets.asset_store import primary_checkout, repository_root
from scripts.qualification.final_scene_assets import (
    add_m8_final_asset_arguments,
    materialize_m8_final_scene_assets,
)
from scripts.robot.drive_genesis_robot import control_environment

_RESET_PLANAR_SPEED_LIMIT_MPS = 0.02
_RESET_ANGULAR_SPEED_LIMIT_RAD_S = 0.05
_RESET_SETTLE_INCREMENT_STEPS = 100
_RESET_ADDITIONAL_SETTLE_LIMIT_STEPS = 500


@dataclass(frozen=True)
class ResetSettlement:
    """Measured developer-only settling before manual authority is enabled."""

    observation: SimulationObservation
    additional_steps: int
    planar_speed_samples_mps: tuple[float, ...]
    angular_speed_samples_rad_s: tuple[float, ...]


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    add_m8_final_asset_arguments(parser)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=_optional_grade, default=3.0)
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
    smoke_mode = parser.add_mutually_exclusive_group()
    smoke_mode.add_argument(
        "--headless-smoke",
        action="store_true",
        help="build, reset, drive, stop and write a report without opening the viewer",
    )
    smoke_mode.add_argument(
        "--viewer-startup-smoke",
        action="store_true",
        help="open the viewer, register manual controls, step once and close",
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
    try:
        observation = loaded.environment.reset(arguments.seed)
        settlement = _settle_stationary_reset(loaded.environment, observation)
    except BaseException:
        loaded.environment.close()
        release_genesis_runtime()
        raise
    print(
        f"Runtime {M8_FINAL_RUNTIME_REVISION}; "
        f"spawn={loaded.spawn_candidate.candidate_id}; "
        f"rigid semantics={loaded.rigid_semantic_count}; "
        f"kinematic semantics={loaded.kinematic_semantic_count}; "
        f"settled pose={settlement.observation.chassis_position_m}; "
        f"additional settle steps={settlement.additional_steps}"
    )
    if arguments.headless_smoke:
        _run_headless_smoke(loaded, arguments.runtime_dir, settlement)
        return
    if arguments.viewer_startup_smoke:
        _run_viewer_startup_smoke(loaded, arguments.runtime_dir, settlement)
        return
    control_environment(loaded.environment, seed=arguments.seed, headless=False)


def _optional_grade(value: str) -> float | None:
    """Accept an explicit grade or preserve the generator's seeded grade."""
    return None if value.lower() == "auto" else float(value)


def _require_stationary_reset(observation: SimulationObservation) -> None:
    """Fail before manual authority when measured reset motion is unsafe."""
    velocity = observation.chassis_velocity
    planar_speed_mps = hypot(*velocity[:2])
    angular_speed_rad_s = hypot(*velocity[3:])
    if planar_speed_mps > _RESET_PLANAR_SPEED_LIMIT_MPS:
        raise RuntimeError(
            f"M8_FINAL_RUNTIME_RESET_PLANAR_SPEED_EXCEEDED:{planar_speed_mps:.9f}"
        )
    if angular_speed_rad_s > _RESET_ANGULAR_SPEED_LIMIT_RAD_S:
        raise RuntimeError(
            f"M8_FINAL_RUNTIME_RESET_ANGULAR_SPEED_EXCEEDED:{angular_speed_rad_s:.9f}"
        )


def _settle_stationary_reset(
    environment: GenesisEnvironment, observation: SimulationObservation
) -> ResetSettlement:
    """Wait bounded simulation time for a safe manual-control reset state."""
    planar_samples: list[float] = []
    angular_samples: list[float] = []
    additional_steps = 0
    while True:
        velocity = observation.chassis_velocity
        planar_samples.append(hypot(*velocity[:2]))
        angular_samples.append(hypot(*velocity[3:]))
        if (
            planar_samples[-1] <= _RESET_PLANAR_SPEED_LIMIT_MPS
            and angular_samples[-1] <= _RESET_ANGULAR_SPEED_LIMIT_RAD_S
        ):
            _require_stationary_reset(observation)
            return ResetSettlement(
                observation=observation,
                additional_steps=additional_steps,
                planar_speed_samples_mps=tuple(planar_samples),
                angular_speed_samples_rad_s=tuple(angular_samples),
            )
        if additional_steps >= _RESET_ADDITIONAL_SETTLE_LIMIT_STEPS:
            _require_stationary_reset(observation)
        environment.step(_RESET_SETTLE_INCREMENT_STEPS)
        additional_steps += _RESET_SETTLE_INCREMENT_STEPS
        observation = environment.observe()


def _run_headless_smoke(
    loaded: M8FinalRuntimeScene,
    runtime_dir: Path,
    settlement: ResetSettlement,
) -> None:
    """Prove bounded wheel motion and measured stop in the complete scene."""
    environment = loaded.environment
    try:
        initial = settlement.observation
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
        stop_speeds_mps: list[float] = []
        stopped = environment.observe()
        for _ in range(3):
            environment.step(100)
            stopped = environment.observe()
            stop_speeds_mps.append(hypot(*stopped.chassis_velocity[:2]))
            if stop_speeds_mps[-1] < 0.02:
                break
        displacement_m = hypot(
            driven.chassis_position_m[0] - initial.chassis_position_m[0],
            driven.chassis_position_m[1] - initial.chassis_position_m[1],
        )
        stopped_speed_mps = stop_speeds_mps[-1]
        if drive.status is not CommandResultStatus.SUCCEEDED or displacement_m <= 0.005:
            raise RuntimeError(
                "M8_FINAL_RUNTIME_DRIVE_MOTION_MISSING:"
                f"{drive.status}:{displacement_m:.9f}"
            )
        if (
            stop.status is not CommandResultStatus.SUCCEEDED
            or stopped_speed_mps >= 0.02
        ):
            raise RuntimeError(
                "M8_FINAL_RUNTIME_MEASURED_STOP_MISSING:"
                f"{stop.status}:{stop_speeds_mps}"
            )
        report = {
            "runtime_revision": M8_FINAL_RUNTIME_REVISION,
            "outcome": "PASSED",
            "spawn_candidate_id": loaded.spawn_candidate.candidate_id,
            "rigid_semantic_count": loaded.rigid_semantic_count,
            "kinematic_semantic_count": loaded.kinematic_semantic_count,
            "drive_displacement_m": displacement_m,
            "stopped_planar_speed_mps": stopped_speed_mps,
            "stop_speed_samples_mps": stop_speeds_mps,
            "stop_settle_steps": 100 * len(stop_speeds_mps),
            "reset_additional_settle_steps": settlement.additional_steps,
            "reset_planar_speed_samples_mps": settlement.planar_speed_samples_mps,
            "reset_angular_speed_samples_rad_s": (
                settlement.angular_speed_samples_rad_s
            ),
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


def _run_viewer_startup_smoke(
    loaded: M8FinalRuntimeScene,
    runtime_dir: Path,
    settlement: ResetSettlement,
) -> None:
    """Prove the built scene owns a viewer that accepts robot keybindings."""
    environment = loaded.environment
    received_events: list[object] = []
    try:
        environment.register_manual_viewer_controls(received_events.append)
        environment.step()
        report = {
            "runtime_revision": M8_FINAL_RUNTIME_REVISION,
            "outcome": "PASSED",
            "spawn_candidate_id": loaded.spawn_candidate.candidate_id,
            "viewer_created": True,
            "manual_keybindings_registered": True,
            "simulation_time_s": environment.clock.now_s,
            "unexpected_startup_events": len(received_events),
            "reset_additional_settle_steps": settlement.additional_steps,
            "reset_planar_speed_samples_mps": settlement.planar_speed_samples_mps,
            "reset_angular_speed_samples_rad_s": (
                settlement.angular_speed_samples_rad_s
            ),
            "claim_boundary": (
                "Viewer construction and manual keybinding registration only. Human "
                "key interaction, visual acceptance, route execution, cleaning "
                "contact, policy behavior, M8 acceptance and M9 acceptance are not "
                "evaluated."
            ),
        }
        runtime_dir.mkdir(parents=True, exist_ok=True)
        report_path = runtime_dir / "viewer-startup-smoke.json"
        report_path.write_text(
            dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(report_path)
    finally:
        environment.close()
        release_genesis_runtime()


if __name__ == "__main__":
    main()
