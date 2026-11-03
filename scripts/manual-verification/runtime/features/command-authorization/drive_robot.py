#!/usr/bin/env python3
"""Drive the MuJoCo robot through the runtime authority path with WASD keys.

The loop is the simulator-neutral :class:`ManualDriveLoop`: it owns the control
tick, refreshes measured safety inputs, sends every actuator command through
`RuntimeController`, and steps the machine. `--scripted` replays the same
key contract on a tick schedule so a recording can be produced without a
field technician.

Controls (terminal, incremental targets):
  MOBILITY  W/S accelerate, A/D steer, C straighten, Space/X stop, M mast mode (toggle)
  MAST      J/L yaw, I/K elevation, U/O extension, 0 home, M return to mobility
  GLOBAL    Q/Esc stop and quit

Controls (viewer, held keys): the same letters as held keys, so W drives while
it is held and releasing it stops the dead-man target. `--viewer` takes the keys
from the window instead of the terminal; with `--scripted` the window only
watches. The window prints this list in its bottom-left corner and `H` expands
or hides it. The left button orbits, the wheel zooms, and closing the window
quits.
"""

from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from collections.abc import Callable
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
    ManualInputSource,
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
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.recording import (
    MuJoCoRecorder,
    follow_camera,
)
from robot_cleaner.simulation.mujoco.viewer import (
    MuJoCoViewer,
    brush_markers,
    presenting,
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
    machine = build_mujoco_backend(
        scene=scene,
        spawn=(None if scene is not None else MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16)),
        seed=arguments.seed,
    )
    print(
        f"Built {machine.scene_stats.body_count} bodies, "
        f"{machine.scene_stats.geom_count} geoms, "
        f"{machine.scene_stats.degree_of_freedom_count} dof in "
        f"{machine.scene_stats.compile_seconds:.3f}s."
    )
    runtime = _mobility_runtime(machine)
    recorder = (
        MuJoCoRecorder(
            machine,
            Path(arguments.video),
            "MuJoCo DRIVE",
            (
                lambda snapshot: follow_camera(
                    machine,
                    snapshot,
                    distance_m=8.0,
                    azimuth_offset_deg=180.0,
                    elevation_deg=-32.0,
                    height_offset_m=1.0,
                ),
                lambda snapshot: follow_camera(
                    machine,
                    snapshot,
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
    viewer = (
        MuJoCoViewer(
            machine,
            shadows=arguments.shadows,
            markers=lambda: (
                brush_markers(machine)
                if runtime.physical_mode is PhysicalMode.MAST_OPERATION
                else ()
            ),
        )
        if arguments.viewer
        else None
    )
    printed_at = [-1]

    def status(
        mode: PhysicalMode,
        drive: DriveTarget,
        mast: MastVelocityTarget,
        snapshot: SimulationRuntimeStateSnapshot,
    ) -> None:
        if arguments.scripted and snapshot.simulation_time_s - printed_at[0] < 1.0:
            return
        printed_at[0] = int(snapshot.simulation_time_s)
        print(
            "\r"
            f"{mode.value} | v={drive.linear_mps:+.2f} w={drive.angular_radps:+.2f} "
            f"| mast={mast.yaw_radps:+.2f}/{mast.elevation_radps:+.2f}/"
            f"{mast.extension_mps:+.2f} "
            f"| pose x={snapshot.chassis_position_m[0]:+.2f} "
            f"y={snapshot.chassis_position_m[1]:+.2f} "
            f"| t={snapshot.simulation_time_s:5.2f}s",
            end="",
            flush=True,
        )

    loop = ManualDriveLoop(
        runtime=runtime,
        machine=machine,
        real_time_pacing=not arguments.scripted,
        status=status,
        on_tick=recorder if viewer is None else presenting(viewer, recorder),
        should_stop=None if viewer is None else _until_closed(viewer),
    )
    if viewer is not None:
        viewer.open()
    if viewer is not None and scripted is None:
        source: ManualInputSource = viewer
    elif scripted is not None:
        source = ScriptedInput(())
    else:
        source = RawTerminal(sys.stdin)
    ticks = 0
    try:
        ticks = loop.run(
            source,
            scripted=scripted,
            maximum_ticks=arguments.max_ticks,
        )
    except KeyboardInterrupt:
        ticks = loop.sequence_id
    finally:
        if viewer is not None:
            viewer.close()
        summary: dict[str, object] = {
            "backend": machine.backend_revision,
            "seed": machine.seed,
            "ticks": ticks,
            "simulation_time_s": machine.clock.now_s,
            "scene": machine.scene_stats.model_dump(mode="json"),
            "faults": [fault.model_dump(mode="json") for fault in machine.faults],
        }
        if viewer is not None:
            summary["viewer_presented_frames"] = viewer.presented
        if recorder is not None:
            summary["recording"] = recorder.close()
            summary["video"] = str(Path(arguments.video).resolve())
        directory = arguments.artifacts_dir
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "drive-summary.json").write_text(
            json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8"
        )
        if recorder is not None:
            target = directory / Path(arguments.video).name
            Path(arguments.video).replace(target)
        machine.close()
    print("\nStopped and closed the MuJoCo scene.")
    print(json.dumps(summary, indent=2, default=str))
    return 0


def _mobility_runtime(machine: MuJoCoBackend) -> RuntimeController:
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _until_closed(viewer: MuJoCoViewer) -> Callable[[], bool]:
    """Stop a run that takes its keys elsewhere when the window is closed."""
    return lambda: viewer.closed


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
            # Mast entry presents the outrigger deployment for about 3 s, so the
            # articulation keys start after it has reached mast operation.
            (380, ("m",)),
            (900, ("j",)),
            (1000, ("i",)),
            (1100, ("u",)),
            (1200, ("o",)),
            (1300, ()),
            (1400, ("m",)),
            (1900, ("w",)),
            (2000, ()),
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
        "--viewer",
        action="store_true",
        help=(
            "open the MuJoCo window and take keys from it instead of the "
            "terminal; with --scripted it only watches"
        ),
    )
    parser.add_argument(
        "--shadows",
        action="store_true",
        help=(
            "draw cast shadows in the window; the terrain heightfield self-shadows "
            "noisily in the classic renderer, so they are off by default"
        ),
    )
    parser.add_argument(
        "--scripted",
        action="store_true",
        help="play back a fixed key schedule instead of reading the terminal",
    )
    parser.add_argument("--max-ticks", type=int, default=None)
    parser.add_argument("--video", default="", help="MP4 output path")
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "artifacts" / "drive",
        help="write the run summary and recording under this directory",
    )
    parser.add_argument(
        "--logs-path", type=Path, default=Path("logs/mujoco-drive.jsonl")
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
