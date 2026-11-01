#!/usr/bin/env python3
"""Control the articulated Genesis robot interactively through runtime safety."""

from __future__ import annotations

import os
import queue
import select
import sys
import termios
import time
import tty
from argparse import ArgumentParser
from collections.abc import Callable
from dataclasses import dataclass
from math import atan2
from pathlib import Path
from types import TracebackType
from typing import Protocol, TextIO

import structlog

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    DriveTarget,
    ManualInputEvent,
    MastTarget,
    MastVelocityTarget,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.runtime.infrastructure.telemetry.events import configure_logging
from robot_cleaner.simulation.genesis import GenesisBackend
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationRuntimeStateSnapshot,
)

CONTROL_PERIOD_S = 0.05
SIMULATED_SUPPORT_LOAD_N = 60.0
logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ManualDriveSmokeResult:
    """Measured stages from the same runtime-authorized targets as held WASD."""

    initial: SimulationRuntimeStateSnapshot
    idle: SimulationRuntimeStateSnapshot
    straight: SimulationRuntimeStateSnapshot
    curved: SimulationRuntimeStateSnapshot
    stopped: SimulationRuntimeStateSnapshot
    stopped_speed_samples_mps: tuple[float, ...]
    actuator_command_count: int


class RawTerminal:
    """Temporarily expose individual key presses from a terminal stream."""

    continuous = False

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._settings: list[int | list[bytes | int]] | None = None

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

    def read_available(self) -> tuple[ManualInputEvent, ...]:
        """Return every key currently buffered without blocking physics."""
        if not select.select([self._stream], [], [], 0.0)[0]:
            return ()
        buffered = os.read(self._stream.fileno(), 1024).decode(errors="ignore")
        return tuple(ManualInputEvent(key, True) for key in buffered)


class ViewerControlBackend(Protocol):
    """The viewer callback interface required by the input queue."""

    def register_manual_viewer_controls(
        self, on_event: Callable[[ManualInputEvent], None]
    ) -> None: ...


class ViewerKeys:
    """Receive robot commands from the focused Genesis viewer window."""

    continuous = True

    def __init__(self, simulator_backend: ViewerControlBackend) -> None:
        self._simulator_backend = simulator_backend
        self._events: queue.SimpleQueue[ManualInputEvent] = queue.SimpleQueue()
        self._event_count = 0

    def __enter__(self) -> ViewerKeys:
        logger.debug("simulation.manual_viewer_input_registering")
        try:
            self._simulator_backend.register_manual_viewer_controls(self._on_event)
        except Exception as error:
            logger.debug(
                "simulation.manual_viewer_input_registration_failed",
                error_type=type(error).__name__,
                error=str(error),
            )
            raise
        logger.debug("simulation.manual_viewer_input_registered")
        logger.debug(
            "simulation.manual_viewer_input_waiting_for_first_event",
            received_event_count=0,
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        logger.debug(
            "simulation.manual_viewer_input_closed",
            received_event_count=self._event_count,
            received_any_event=self._event_count > 0,
        )

    def read_available(self) -> tuple[ManualInputEvent, ...]:
        """Drain viewer-thread callbacks without blocking the physics loop."""
        buffered: list[ManualInputEvent] = []
        while True:
            try:
                buffered.append(self._events.get_nowait())
            except queue.Empty:
                return tuple(buffered)

    def _on_event(self, event: ManualInputEvent) -> None:
        """Capture one raw viewer callback before the simulation loop consumes it."""
        self._event_count += 1
        logger.debug(
            "simulation.manual_viewer_input_received",
            key=event.key,
            pressed=event.pressed,
            received_event_count=self._event_count,
        )
        self._events.put(event)


def main() -> None:
    arguments = _parser().parse_args()
    configure_logging(arguments.logs_path)
    print("Building the Genesis driving scene...")
    simulator_backend = GenesisBackend(
        seed=arguments.seed,
        solver_substeps=arguments.solver_substeps,
        show_viewer=not arguments.headless,
        manual_viewer_controls=not arguments.headless,
    )
    run_manual_control_loop(
        simulator_backend,
        seed=arguments.seed,
        viewer_controls=not arguments.headless,
    )


def run_manual_control_loop(
    simulator_backend: GenesisBackend,
    *,
    seed: int,
    viewer_controls: bool = False,
) -> None:
    """Run the shared safety-authorized manual loop for one built scene."""
    runtime: RuntimeController | None = None
    sequence_id = 0
    drive_target = DriveTarget()
    mast_target = MastTarget()
    mast_velocity_target = MastVelocityTarget()
    pressed_keys: set[str] = set()
    exit_requested = False
    try:
        runtime = _mobility_runtime(simulator_backend, seed)
        _print_controls(viewer_controls=viewer_controls)
        key_source = (
            ViewerKeys(simulator_backend) if viewer_controls else RawTerminal(sys.stdin)
        )
        with key_source as controls:
            while not exit_requested:
                started_at = time.monotonic()
                input_events = controls.read_available()
                drive_transitions: list[DriveTarget] = []
                repeated_hold_event_count = 0
                for event in input_events:
                    key = event.key
                    combined = key.lower()
                    held_press_changed = False
                    if controls.continuous:
                        was_pressed = combined in pressed_keys
                        if event.pressed:
                            pressed_keys.add(combined)
                        else:
                            pressed_keys.discard(combined)
                        held_press_changed = event.pressed != was_pressed
                        if event.pressed and not held_press_changed:
                            repeated_hold_event_count += 1
                    if not event.pressed:
                        if (
                            controls.continuous
                            and held_press_changed
                            and runtime.physical_mode is PhysicalMode.MOBILITY
                            and combined in {"w", "a", "s", "d"}
                        ):
                            drive_transitions.append(
                                DriveTarget.from_pressed(pressed_keys)
                            )
                        continue
                    if combined in {"q", "\x1b"}:
                        exit_requested = True
                        break
                    if key == " " or combined == "x":
                        pressed_keys.clear()
                        drive_target = DriveTarget()
                        mast_velocity_target = MastVelocityTarget()
                        simulator_backend.halt_motion()
                        continue
                    if runtime.physical_mode is PhysicalMode.MOBILITY:
                        if combined == "m":
                            pressed_keys.clear()
                            sequence_id, mast_target = _enter_mast_mode(
                                runtime, simulator_backend, sequence_id
                            )
                            drive_target = DriveTarget()
                            mast_velocity_target = MastVelocityTarget()
                            continue
                        if controls.continuous:
                            if combined == "c":
                                steering_was_active = bool(
                                    pressed_keys.intersection({"a", "d"})
                                )
                                pressed_keys.difference_update({"a", "d"})
                            else:
                                steering_was_active = False
                            if (
                                combined in {"w", "a", "s", "d"} and held_press_changed
                            ) or (combined == "c" and steering_was_active):
                                drive_transitions.append(
                                    DriveTarget.from_pressed(pressed_keys)
                                )
                        else:
                            drive_target, _ = drive_target.apply(key)
                        continue
                    if combined == "v":
                        pressed_keys.clear()
                        sequence_id = _enter_mobility_mode(
                            runtime, simulator_backend, sequence_id
                        )
                        drive_target = DriveTarget()
                        mast_velocity_target = MastVelocityTarget()
                        continue
                    if controls.continuous:
                        if combined == "0":
                            pressed_keys.clear()
                            mast_target = MastTarget()
                            sequence_id += 1
                            _require_mast(
                                runtime, simulator_backend, sequence_id, mast_target
                            )
                        continue
                    updated_target = mast_target.apply(key)
                    if updated_target != mast_target:
                        mast_target = updated_target
                        sequence_id += 1
                        _require_mast(
                            runtime, simulator_backend, sequence_id, mast_target
                        )
                if controls.continuous:
                    if runtime.physical_mode is PhysicalMode.MOBILITY:
                        drive_target = DriveTarget.from_pressed(pressed_keys)
                    else:
                        mast_velocity_target = MastVelocityTarget.from_pressed(
                            pressed_keys
                        )
                if input_events:
                    logger.debug(
                        "simulation.manual_input_applied",
                        source="viewer" if controls.continuous else "terminal",
                        input_event_count=len(input_events),
                        repeated_hold_event_count=repeated_hold_event_count,
                        physical_mode=runtime.physical_mode.value,
                        pressed_keys=tuple(sorted(pressed_keys)),
                        drive_linear_mps=drive_target.linear_mps,
                        drive_angular_radps=drive_target.angular_radps,
                        mast_yaw_rad=mast_target.yaw_rad,
                        mast_elevation_rad=mast_target.elevation_rad,
                        mast_extension_m=mast_target.extension_m,
                        mast_yaw_radps=mast_velocity_target.yaw_radps,
                        mast_elevation_radps=mast_velocity_target.elevation_radps,
                        mast_extension_mps=mast_velocity_target.extension_mps,
                    )
                if exit_requested:
                    break
                if runtime.physical_mode is PhysicalMode.MOBILITY:
                    # Genesis physics can take longer than a short key tap. Preserve
                    # every run state transition except the final run state, which the normal
                    # cycle below applies. Otherwise a press and release queued during
                    # one step collapse to an idle target and the robot never moves.
                    for transition in drive_transitions[:-1]:
                        sequence_id += 1
                        _require_drive(
                            runtime, simulator_backend, sequence_id, transition
                        )
                        transition_remaining_steps = max(
                            0,
                            round(CONTROL_PERIOD_S / simulator_backend.time_step_s) - 1,
                        )
                        if transition_remaining_steps:
                            simulator_backend.step(transition_remaining_steps)
                        logger.debug(
                            "simulation.manual_drive_transition_applied",
                            source="viewer",
                            actuator_command_sequence_id=sequence_id,
                            drive_linear_mps=transition.linear_mps,
                            drive_angular_radps=transition.angular_radps,
                            reason="coalesced_viewer_input",
                        )
                    sequence_id += 1
                    _require_drive(
                        runtime, simulator_backend, sequence_id, drive_target
                    )
                    steps_already_advanced = 1
                elif controls.continuous:
                    sequence_id += 1
                    _require_mast_velocity(
                        runtime, simulator_backend, sequence_id, mast_velocity_target
                    )
                    steps_already_advanced = 1
                else:
                    steps_already_advanced = 0
                remaining_steps = max(
                    0,
                    round(CONTROL_PERIOD_S / simulator_backend.time_step_s)
                    - steps_already_advanced,
                )
                if remaining_steps:
                    simulator_backend.step(remaining_steps)
                _print_status(
                    simulator_backend,
                    runtime.physical_mode,
                    drive_target,
                    mast_velocity_target,
                )
                remaining_wall_s = CONTROL_PERIOD_S - (time.monotonic() - started_at)
                if remaining_wall_s > 0.0:
                    time.sleep(remaining_wall_s)
    except KeyboardInterrupt:
        pass
    finally:
        if runtime is not None:
            sequence_id += 1
            _stop(runtime, simulator_backend, sequence_id)
        else:
            simulator_backend.halt_motion()
        simulator_backend.close()
        print("\nStopped and closed the Genesis scene.")


def run_manual_drive_smoke(
    simulator_backend: GenesisBackend,
    *,
    seed: int,
    idle_cycles: int = 40,
    straight_cycles: int = 20,
    curved_cycles: int = 20,
    stop_cycles: int = 40,
) -> ManualDriveSmokeResult:
    """Exercise sustained idle, W, W+A and release through runtime authority."""
    if min(idle_cycles, straight_cycles, curved_cycles, stop_cycles) <= 0:
        raise ValueError("manual drive smoke cycles must be positive")
    runtime = _mobility_runtime(simulator_backend, seed)
    sequence_id = 0
    initial = simulator_backend.observe()
    try:
        sequence_id, idle, _ = _run_drive_cycles(
            runtime, simulator_backend, sequence_id, DriveTarget(), idle_cycles
        )
        sequence_id, straight, _ = _run_drive_cycles(
            runtime,
            simulator_backend,
            sequence_id,
            DriveTarget.from_pressed({"w"}),
            straight_cycles,
        )
        sequence_id, curved, _ = _run_drive_cycles(
            runtime,
            simulator_backend,
            sequence_id,
            DriveTarget.from_pressed({"w", "a"}),
            curved_cycles,
        )
        sequence_id, stopped, stop_speeds = _run_drive_cycles(
            runtime, simulator_backend, sequence_id, DriveTarget(), stop_cycles
        )
        return ManualDriveSmokeResult(
            initial=initial,
            idle=idle,
            straight=straight,
            curved=curved,
            stopped=stopped,
            stopped_speed_samples_mps=stop_speeds,
            actuator_command_count=sequence_id,
        )
    finally:
        _stop(runtime, simulator_backend, sequence_id + 1)


def _run_drive_cycles(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
    target: DriveTarget,
    cycles: int,
) -> tuple[int, SimulationRuntimeStateSnapshot, tuple[float, ...]]:
    """Advance one repeatable control phase without wall-clock pacing."""
    speeds_mps: list[float] = []
    runtime_snapshot = simulator_backend.observe()
    remaining_steps = max(
        0, round(CONTROL_PERIOD_S / simulator_backend.time_step_s) - 1
    )
    for _ in range(cycles):
        sequence_id += 1
        _require_drive(runtime, simulator_backend, sequence_id, target)
        if remaining_steps:
            simulator_backend.step(remaining_steps)
        runtime_snapshot = simulator_backend.observe()
        speeds_mps.append(
            (
                runtime_snapshot.chassis_velocity[0] ** 2
                + runtime_snapshot.chassis_velocity[1] ** 2
            )
            ** 0.5
        )
    return sequence_id, runtime_snapshot, tuple(speeds_mps)


def _mobility_runtime(
    simulator_backend: GenesisBackend, seed: int
) -> RuntimeController:
    runtime = RuntimeController(
        simulator_backend=simulator_backend,
        clock=simulator_backend.clock,
        safety_inputs=SafetyInputs(observed_at_s=simulator_backend.clock.now_s),
    )
    runtime.persist_run_seed(seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return runtime


def _require_drive(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
    target: DriveTarget,
) -> None:
    runtime.update_safety_inputs(
        SafetyInputs(observed_at_s=simulator_backend.clock.now_s)
    )
    result = runtime.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=sequence_id,
            issued_at_s=simulator_backend.clock.now_s,
            linear_velocity_mps=target.linear_mps,
            angular_velocity_radps=target.angular_radps,
        )
    )
    if isinstance(result, CommandRejectionReason):
        raise RuntimeError(f"runtime rejected drive command: {result.value}")
    if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
        detail = _latest_fault_detail(simulator_backend)
        suffix = f": {detail}" if detail is not None else ""
        raise RuntimeError(
            f"Genesis rejected drive command: {result.failure_reason}{suffix}"
        )


def _latest_fault_detail(simulator_backend: GenesisBackend) -> str | None:
    """Expose the bounded simulator-neutral fault detail to the local field technician."""
    return simulator_backend.faults[-1].detail if simulator_backend.faults else None


def _require_mast(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
    target: MastTarget,
) -> None:
    runtime.update_safety_inputs(_mast_safety_inputs(simulator_backend.clock.now_s))
    result = runtime.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=sequence_id,
            issued_at_s=simulator_backend.clock.now_s,
            yaw_rad=target.yaw_rad,
            elevation_rad=target.elevation_rad,
            extension_m=target.extension_m,
        )
    )
    if isinstance(result, CommandRejectionReason):
        raise RuntimeError(f"runtime rejected mast command: {result.value}")
    if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
        raise RuntimeError(f"Genesis rejected mast command: {result.failure_reason}")


def _require_mast_velocity(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
    target: MastVelocityTarget,
) -> None:
    runtime.update_safety_inputs(_mast_safety_inputs(simulator_backend.clock.now_s))
    result = runtime.execute_mast_velocity(
        MastVelocityActuatorCommand(
            sequence_id=sequence_id,
            issued_at_s=simulator_backend.clock.now_s,
            yaw_velocity_radps=target.yaw_radps,
            elevation_velocity_radps=target.elevation_radps,
            extension_velocity_mps=target.extension_mps,
        )
    )
    if isinstance(result, CommandRejectionReason):
        raise RuntimeError(f"runtime rejected mast velocity: {result.value}")
    if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
        raise RuntimeError(f"Genesis rejected mast velocity: {result.failure_reason}")


def _enter_mast_mode(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
) -> tuple[int, MastTarget]:
    sequence_id += 1
    _require_drive(runtime, simulator_backend, sequence_id, DriveTarget())
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(_mast_safety_inputs(simulator_backend.clock.now_s))
    runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
    target = MastTarget()
    sequence_id += 1
    _require_mast(runtime, simulator_backend, sequence_id, target)
    return sequence_id, target


def _enter_mobility_mode(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
) -> int:
    sequence_id += 1
    _require_mast(runtime, simulator_backend, sequence_id, MastTarget.mobility_hold())
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    runtime.update_safety_inputs(_mobility_safety_inputs(simulator_backend.clock.now_s))
    runtime.transition_physical_mode(PhysicalMode.MOBILITY)
    return sequence_id


def _mast_safety_inputs(observed_at_s: float) -> SafetyInputs:
    return SafetyInputs(
        observed_at_s=observed_at_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=SIMULATED_SUPPORT_LOAD_N,
        right_support_load_n=SIMULATED_SUPPORT_LOAD_N,
    )


def _mobility_safety_inputs(observed_at_s: float) -> SafetyInputs:
    return SafetyInputs(observed_at_s=observed_at_s)


def _stop(
    runtime: RuntimeController,
    simulator_backend: GenesisBackend,
    sequence_id: int,
) -> None:
    try:
        if runtime.physical_mode is PhysicalMode.MOBILITY:
            _require_drive(runtime, simulator_backend, sequence_id, DriveTarget())
        elif runtime.physical_mode is PhysicalMode.MAST_OPERATION:
            _require_mast_velocity(
                runtime, simulator_backend, sequence_id, MastVelocityTarget()
            )
    except Exception as error:  # the adapter halt remains the final fail-safe
        print(
            f"\nRuntime stop failed ({error}); applying adapter halt.", file=sys.stderr
        )
    finally:
        simulator_backend.halt_motion()


def _print_status(
    simulator_backend: GenesisBackend,
    mode: PhysicalMode,
    drive_target: DriveTarget,
    mast_velocity_target: MastVelocityTarget,
) -> None:
    runtime_snapshot = simulator_backend.observe()
    w, x, y, z = runtime_snapshot.chassis_quaternion_wxyz
    yaw = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    position = runtime_snapshot.chassis_position_m
    if mode is PhysicalMode.MOBILITY:
        target_status = (
            f"v={drive_target.linear_mps:+.2f} m/s "
            f"w={drive_target.angular_radps:+.2f} rad/s"
        )
    else:
        joints = runtime_snapshot.joint_positions
        target_status = (
            f"mast yaw={joints[ActuatorId.MAST_YAW]:+.2f} "
            f"elev={joints[ActuatorId.MAST_ELEVATION]:+.2f} "
            f"ext={joints[ActuatorId.MAST_EXTENSION]:.2f} m | "
            f"jog={mast_velocity_target.yaw_radps:+.2f}/"
            f"{mast_velocity_target.elevation_radps:+.2f}/"
            f"{mast_velocity_target.extension_mps:+.2f}"
        )
    print(
        "\r"
        f"{mode.value} | {target_status} | "
        f"pose x={position[0]:+.2f} y={position[1]:+.2f} yaw={yaw:+.2f}",
        end="",
        flush=True,
    )


def _print_controls(*, viewer_controls: bool) -> None:
    control_focus = "Genesis viewer window" if viewer_controls else "terminal"
    mast_controls = (
        "hold Left/Right yaw, Up/Down raise/lower, PageUp/PageDown extend/retract"
        if viewer_controls
        else "J/L yaw left/right, I/K raise/lower, U/O extend/retract"
    )
    print(
        f"Controls (focus the {control_focus}):\n"
        "  MOBILITY  hold W/S drive, hold A/D steer, C straighten, M mast mode\n"
        f"  MAST      {mast_controls}\n"
        "            0 operating home, V park mast and return to mobility\n"
        "  GLOBAL    Space/X stop or hold, Q/Esc stop and quit"
    )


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
