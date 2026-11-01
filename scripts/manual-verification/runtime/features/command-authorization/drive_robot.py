#!/usr/bin/env python3
"""Drive the MuJoCo robot through the runtime authority path with WASD keys.

The loop is the simulator-neutral :class:`ManualDriveLoop`: it owns the control
tick, refreshes measured safety inputs, sends every command through
`RuntimeController`, and steps the environment. `--scripted` replays the same
key contract on a tick schedule so a recording can be produced without an
operator.

Controls (terminal, incremental targets):
  MOBILITY  W/S accelerate, A/D steer, C straighten, Space/X stop, M mast mode
  MAST      J/L yaw, I/K elevation, U/O extension, 0 home, V return to mobility
  GLOBAL    Q/Esc stop and quit

Controls (viewer, held keys): the same letters as held keys.
"""

from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from pathlib import Path

import structlog

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.manual_loop import (
    ManualDriveLoop,
    RawTerminal,
    ScriptedInput,
    mobility_safety_inputs,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    DriveTarget,
    MastVelocityTarget,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.models import SimulationRuntimeStateSnapshot
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoEnvironment,
    MuJoCoSpawn,
    build_mujoco_environment,
)
from robot_cleaner.simulation.mujoco.recording import (
    MuJoCoRecorder,
    follow_camera,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)

logger = structlog.get_logger(__name__)

DEFAULT_PROFILE = "dublin-operable-windows"
DEFAULT_SEED = 801


def main() -> int:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    scene = (
        None
        if arguments.flat
        else ResidentialSceneGenerator().generate(arguments.seed, arguments.profile)
    )
    print(
        "Building the MuJoCo scene..."
        if scene is not None
        else "Building the MuJoCo flat-ground scene..."
    )
    environment = build_mujoco_environment(
        scene=scene,
        spawn=(None if scene is not None else MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16)),
        seed=arguments.seed,
    )
    print(
        f"Built {environment.scene_stats.body_count} bodies, "
        f"{environment.scene_stats.geom_count} geoms, "
        f"{environment.scene_stats.degree_of_freedom_count} dof in "
        f"{environment.scene_stats.compile_seconds:.3f}s."
    )
    runtime = _mobility_runtime(environment)
    recorder = (
        MuJoCoRecorder(
            environment,
            Path(arguments.video),
            "MuJoCo DRIVE",
            (
                lambda observation: follow_camera(
                    environment,
                    observation,
                    distance_m=8.0,
                    azimuth_offset_deg=180.0,
                    elevation_deg=-32.0,
                    height_offset_m=1.0,
                ),
                lambda observation: follow_camera(
                    environment,
                    observation,
                    distance_m=3.5,
                    azimuth_offset_deg=-60.0,
                    elevation_deg=-12.0,
                    height_offset_m=1.4,
                ),
            ),
        )
        if arguments.video
        else None
    )
    scripted = _scripted_input(arguments) if arguments.scripted else None
    printed_at = [-1]

    def status(
        mode: PhysicalMode,
        drive: DriveTarget,
        mast: MastVelocityTarget,
        observation: SimulationRuntimeStateSnapshot,
    ) -> None:
        if arguments.scripted and observation.simulation_time_s - printed_at[0] < 1.0:
            return
        printed_at[0] = int(observation.simulation_time_s)
        print(
            "\r"
            f"{mode.value} | v={drive.linear_mps:+.2f} w={drive.angular_radps:+.2f} "
            f"| mast={mast.yaw_radps:+.2f}/{mast.elevation_radps:+.2f}/"
            f"{mast.extension_mps:+.2f} "
            f"| pose x={observation.chassis_position_m[0]:+.2f} "
            f"y={observation.chassis_position_m[1]:+.2f} "
            f"| t={observation.simulation_time_s:5.2f}s",
            end="",
            flush=True,
        )

    loop = ManualDriveLoop(
        runtime=runtime,
        machine=environment,
        real_time_pacing=not arguments.scripted,
        status=status,
        on_tick=recorder,
    )
    ticks = 0
    try:
        ticks = loop.run(
            ScriptedInput(()) if scripted is not None else RawTerminal(sys.stdin),
            scripted=scripted,
            maximum_ticks=arguments.max_ticks,
        )
    except KeyboardInterrupt:
        ticks = loop.sequence_id
    finally:
        summary: dict[str, object] = {
            "backend": environment.backend_revision,
            "seed": environment.seed,
            "ticks": ticks,
            "simulation_time_s": environment.clock.now_s,
            "scene": environment.scene_stats.model_dump(mode="json"),
            "faults": [fault.model_dump(mode="json") for fault in environment.faults],
        }
        if recorder is not None:
            summary["recording"] = recorder.close()
            summary["video"] = str(Path(arguments.video).resolve())
        if arguments.evidence_dir:
            directory = Path(arguments.evidence_dir)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "drive-summary.json").write_text(
                json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8"
            )
            if recorder is not None:
                target = directory / Path(arguments.video).name
                Path(arguments.video).replace(target)
        environment.close()
    print("\nStopped and closed the MuJoCo scene.")
    print(json.dumps(summary, indent=2, default=str))
    return 0


def _mobility_runtime(environment: MuJoCoEnvironment) -> RuntimeController:
    runtime = RuntimeController(
        simulator_backend=environment,
        clock=environment.clock,
        safety_inputs=mobility_safety_inputs(environment.clock.now_s),
    )
    runtime.persist_run_seed(environment.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _scripted_input(arguments: object) -> ScriptedInput:
    """A fixed-tick schedule that exercises every accepted key without a person."""
    del arguments
    return ScriptedInput(
        (
            (0, ()),
            (20, ("w",)),
            (120, ("w", "a")),
            (190, ("w", "d")),
            (260, ("s",)),
            (320, ()),
            (380, ("m",)),
            (520, ("j",)),
            (610, ("i",)),
            (700, ("u",)),
            (820, ("o",)),
            (900, ()),
            (980, ("v",)),
            (1080, ("w",)),
            (1180, ()),
        )
    )


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--flat",
        action="store_true",
        help="use a flat test ground instead of the generated scene",
    )
    parser.add_argument(
        "--scripted",
        action="store_true",
        help="replay a fixed key schedule instead of reading the terminal",
    )
    parser.add_argument("--max-ticks", type=int, default=None)
    parser.add_argument("--video", default="", help="MP4 output path")
    parser.add_argument(
        "--evidence-dir",
        default="",
        help="write the run summary and recording under this directory",
    )
    parser.add_argument(
        "--logs-path", type=Path, default=Path("logs/mujoco-drive.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
