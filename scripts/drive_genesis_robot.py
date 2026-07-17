#!/usr/bin/env python3
"""Drive the articulated Genesis robot interactively through runtime safety."""

from __future__ import annotations

import os
import select
import sys
import termios
import time
import tty
from argparse import ArgumentParser
from dataclasses import dataclass
from math import atan2
from pathlib import Path
from types import TracebackType
from typing import TextIO

from robot_cleaner.domain.commands import DriveVelocityCommand
from robot_cleaner.domain.faults import CommandRejectionReason
from robot_cleaner.domain.observations import SafetyInputs
from robot_cleaner.domain.results import CommandResultStatus
from robot_cleaner.runtime.controller import RuntimeController
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.telemetry.logger import configure_logging

LINEAR_STEP_MPS = 0.05
ANGULAR_STEP_RADPS = 0.10
MAXIMUM_LINEAR_MPS = 0.20
MAXIMUM_ANGULAR_RADPS = 0.30
CONTROL_PERIOD_S = 0.05


@dataclass(frozen=True)
class DriveTarget:
    """The bounded velocity target adjusted by terminal key presses."""

    linear_mps: float = 0.0
    angular_radps: float = 0.0

    def apply(self, key: str) -> tuple[DriveTarget, bool]:
        """Return the target produced by one key and whether to exit."""
        normalized = key.lower()
        if normalized in {"q", "\x1b"}:
            return DriveTarget(), True
        if key == " " or normalized == "x":
            return DriveTarget(), False
        if normalized == "c":
            return DriveTarget(self.linear_mps, 0.0), False
        if normalized == "w":
            return DriveTarget(
                _increment(self.linear_mps, LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS),
                self.angular_radps,
            ), False
        if normalized == "s":
            return DriveTarget(
                _increment(self.linear_mps, -LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS),
                self.angular_radps,
            ), False
        if normalized == "a":
            return DriveTarget(
                self.linear_mps,
                _increment(
                    self.angular_radps,
                    ANGULAR_STEP_RADPS,
                    MAXIMUM_ANGULAR_RADPS,
                ),
            ), False
        if normalized == "d":
            return DriveTarget(
                self.linear_mps,
                _increment(
                    self.angular_radps,
                    -ANGULAR_STEP_RADPS,
                    MAXIMUM_ANGULAR_RADPS,
                ),
            ), False
        return self, False


class RawTerminal:
    """Temporarily expose individual key presses from a terminal stream."""

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._settings: list[object] | None = None

    def __enter__(self) -> RawTerminal:
        if not self._stream.isatty():
            raise RuntimeError("interactive driving requires a TTY")
        self._settings = termios.tcgetattr(self._stream.fileno())
        tty.setcbreak(self._stream.fileno())
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._settings is not None:
            termios.tcsetattr(self._stream.fileno(), termios.TCSADRAIN, self._settings)

    def read_available(self) -> str:
        """Return every key currently buffered without blocking physics."""
        if not select.select([self._stream], [], [], 0.0)[0]:
            return ""
        return os.read(self._stream.fileno(), 1024).decode(errors="ignore")


def main() -> None:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    print("Building the Genesis driving scene...")
    environment = GenesisEnvironment(
        seed=arguments.seed,
        solver_substeps=arguments.solver_substeps,
        show_viewer=not arguments.headless,
    )
    runtime: RuntimeController | None = None
    sequence_id = 0
    target = DriveTarget()
    exit_requested = False
    try:
        runtime = _mobility_runtime(environment, arguments.seed)
        print(
            "Controls (keep this terminal focused): W/S throttle, A/D steering, "
            "C straighten, Space/X stop, Q/Esc stop and quit."
        )
        with RawTerminal(sys.stdin) as terminal:
            while not exit_requested:
                started_at = time.monotonic()
                for key in terminal.read_available():
                    target, exit_requested = target.apply(key)
                if exit_requested:
                    break
                sequence_id += 1
                _require_drive(runtime, environment, sequence_id, target)
                remaining_steps = max(
                    0, round(CONTROL_PERIOD_S / environment.time_step_s) - 1
                )
                if remaining_steps:
                    environment.step(remaining_steps)
                _print_status(environment, target)
                remaining_wall_s = CONTROL_PERIOD_S - (time.monotonic() - started_at)
                if remaining_wall_s > 0.0:
                    time.sleep(remaining_wall_s)
    except KeyboardInterrupt:
        pass
    finally:
        if runtime is not None:
            sequence_id += 1
            _stop(runtime, environment, sequence_id)
        else:
            environment.halt_motion()
        environment.close()
        print("\nStopped and closed the Genesis scene.")


def _mobility_runtime(environment: GenesisEnvironment, seed: int) -> RuntimeController:
    runtime = RuntimeController(
        environment=environment,
        clock=environment.clock,
        safety_inputs=SafetyInputs(observed_at_s=environment.clock.now_s),
    )
    runtime.record_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _require_drive(
    runtime: RuntimeController,
    environment: GenesisEnvironment,
    sequence_id: int,
    target: DriveTarget,
) -> None:
    runtime.update_safety_inputs(SafetyInputs(observed_at_s=environment.clock.now_s))
    result = runtime.execute_drive(
        DriveVelocityCommand(
            sequence_id=sequence_id,
            issued_at_s=environment.clock.now_s,
            linear_velocity_mps=target.linear_mps,
            angular_velocity_radps=target.angular_radps,
        )
    )
    if isinstance(result, CommandRejectionReason):
        raise RuntimeError(f"runtime rejected drive command: {result.value}")
    if result.status is not CommandResultStatus.SUCCEEDED:
        raise RuntimeError(f"Genesis rejected drive command: {result.failure_reason}")


def _stop(
    runtime: RuntimeController,
    environment: GenesisEnvironment,
    sequence_id: int,
) -> None:
    try:
        _require_drive(runtime, environment, sequence_id, DriveTarget())
    except Exception as error:  # the adapter halt remains the final fail-safe
        print(
            f"\nRuntime stop failed ({error}); applying adapter halt.", file=sys.stderr
        )
    finally:
        environment.halt_motion()


def _print_status(environment: GenesisEnvironment, target: DriveTarget) -> None:
    observation = environment.observe()
    w, x, y, z = observation.chassis_quaternion_wxyz
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    position = observation.chassis_position_m
    print(
        "\r"
        f"target v={target.linear_mps:+.2f} m/s "
        f"w={target.angular_radps:+.2f} rad/s | "
        f"pose x={position[0]:+.2f} y={position[1]:+.2f} yaw={yaw:+.2f}",
        end="",
        flush=True,
    )


def _increment(value: float, delta: float, limit: float) -> float:
    return round(max(-limit, min(limit, value + delta)), 10)


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=41)
    parser.add_argument("--solver-substeps", type=int, default=2)
    parser.add_argument(
        "--logs-path",
        type=Path,
        default=Path("logs/genesis-drive.jsonl"),
        help="append structured runtime events to this ignored local path",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="run without a viewer (primarily useful for diagnostics)",
    )
    return parser


if __name__ == "__main__":
    main()
