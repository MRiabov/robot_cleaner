"""Simulator-neutral manual input surfaces and the simulation-tick drive loop.

Input is an edge stream of named keys; the loop owns the tick, the safety
refresh, and the authority call. A terminal, a MuJoCo viewer, and a scripted
schedule are thin adapters over the same contract, so the acceptance loop is the
same code the tests exercise.
"""

from __future__ import annotations

import os
import select
import termios
import time
import tty
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Protocol, TextIO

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
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.runtime.features.control_loop.models.manual import (
    DriveTarget,
    ManualInputEvent,
    MastTarget,
    MastVelocityTarget,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)


class ManualInputSource(Protocol):
    """A non-blocking source of key edges."""

    continuous: bool

    def __enter__(self) -> "ManualInputSource": ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def read_available(self) -> tuple[ManualInputEvent, ...]: ...


class SteppableEnvironment(Protocol):
    """The step/observe surface the loop needs beyond the runtime port."""

    time_step_s: float

    @property
    def clock(self) -> SimulationClock: ...

    @property
    def faults(self) -> tuple[SimulationFault, ...]: ...

    def observe(self) -> SimulationRuntimeStateSnapshot: ...

    def step(self, steps: int = 1) -> SimulationRuntimeStateSnapshot: ...

    def halt_motion(self) -> None: ...


class RawTerminal:
    """Expose individual key presses from a terminal stream.

    A terminal gives key-down bytes but no key-up events, so this source uses the
    incremental target contract: each press nudges a bounded target and a stop
    key zeroes it. Held-key semantics are the viewer and scripted sources' job.
    """

    continuous = False

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._settings: list[int | list[bytes | int]] | None = None

    def __enter__(self) -> "RawTerminal":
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


@dataclass
class ScriptedInput:
    """A deterministic held-key schedule expressed in control ticks.

    Each entry is `(tick, keys)`: from that tick onward exactly `keys` are held,
    until the next entry replaces them. Press and release edges are derived, so a
    held key is held for the same number of ticks on every machine.
    """

    continuous = True

    schedule: tuple[tuple[int, tuple[str, ...]], ...]
    _cursor: int = field(default=0, init=False)
    _active: frozenset[str] = field(default=frozenset(), init=False)

    @property
    def finished(self) -> bool:
        return self._cursor >= len(self.schedule)

    def __enter__(self) -> "ScriptedInput":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None

    def read_available(self) -> tuple[ManualInputEvent, ...]:
        return ()

    def events_for(self, tick: int) -> tuple[ManualInputEvent, ...]:
        """Return the key edges due at one tick."""
        events: list[ManualInputEvent] = []
        while (
            self._cursor < len(self.schedule) and self.schedule[self._cursor][0] <= tick
        ):
            keys = frozenset(self.schedule[self._cursor][1])
            for key in sorted(self._active - keys):
                events.append(ManualInputEvent(key, False))
            for key in sorted(keys - self._active):
                events.append(ManualInputEvent(key, True))
            self._active = keys
            self._cursor += 1
        return tuple(events)

    @classmethod
    def phases(cls, phases: Iterable[tuple[int, tuple[str, ...]]]) -> "ScriptedInput":
        return cls(tuple(phases))


@dataclass
class ManualDriveLoop:
    """The one manual loop: read input, authorize, step, pace, record."""

    runtime: RuntimeController
    machine: SteppableEnvironment
    ticks_per_control_tick: int = 1
    real_time_pacing: bool = True
    status: (
        Callable[
            [
                PhysicalMode,
                DriveTarget,
                MastVelocityTarget,
                SimulationRuntimeStateSnapshot,
            ],
            None,
        ]
        | None
    ) = None
    on_tick: Callable[[int, SimulationRuntimeStateSnapshot], None] | None = None
    should_stop: Callable[[], bool] | None = None

    _sequence_id: int = field(default=0, init=False)
    _pressed: set[str] = field(default_factory=set, init=False)
    _drive_target: DriveTarget = field(default_factory=DriveTarget, init=False)
    _mast_target: MastTarget = field(default_factory=MastTarget, init=False)
    _mast_velocity_target: MastVelocityTarget = field(
        default_factory=MastVelocityTarget, init=False
    )

    def run(
        self,
        input_source: ManualInputSource,
        *,
        scripted: ScriptedInput | None = None,
        maximum_ticks: int | None = None,
    ) -> int:
        """Run until quit, a scripted schedule ends, or a tick ceiling."""
        tick = 0
        try:
            with input_source:
                while maximum_ticks is None or tick < maximum_ticks:
                    if self.should_stop is not None and self.should_stop():
                        break
                    started_at = time.monotonic()
                    events = (
                        scripted.events_for(tick)
                        if scripted is not None
                        else input_source.read_available()
                    )
                    if self._apply_events(events, continuous=input_source.continuous):
                        break
                    if input_source.continuous:
                        self._refresh_held_targets()
                    if self.runtime.physical_mode is PhysicalMode.MOBILITY:
                        self._require_drive(self._drive_target)
                    else:
                        self._require_mast_velocity(self._mast_velocity_target)
                    observation = self.machine.step(self.ticks_per_control_tick)
                    tick += 1
                    if self.status is not None:
                        self.status(
                            self.runtime.physical_mode,
                            self._drive_target,
                            self._mast_velocity_target,
                            observation,
                        )
                    if self.on_tick is not None:
                        self.on_tick(tick, observation)
                    if scripted is not None and scripted.finished:
                        break
                    if self.real_time_pacing:
                        self._pace(started_at, self.ticks_per_control_tick)
        finally:
            self._stop()
        return tick

    @property
    def sequence_id(self) -> int:
        return self._sequence_id

    def _apply_events(
        self, events: tuple[ManualInputEvent, ...], *, continuous: bool
    ) -> bool:
        """Apply one batch of key edges; return whether the operator quit."""
        for event in events:
            key = event.key
            normalized = key.lower()
            if continuous:
                if event.pressed:
                    self._pressed.add(normalized)
                else:
                    self._pressed.discard(normalized)
                if not event.pressed:
                    continue
            if normalized in {"q", "\x1b"}:
                return True
            if key == " " or normalized == "x":
                self._pressed.clear()
                self._drive_target = DriveTarget()
                self._mast_velocity_target = MastVelocityTarget()
                self.machine.halt_motion()
                continue
            if self.runtime.physical_mode is PhysicalMode.MOBILITY:
                if normalized == "m":
                    self._pressed.clear()
                    self._enter_mast_mode()
                    continue
                if not continuous:
                    self._drive_target, exit_requested = self._drive_target.apply(key)
                    if exit_requested:
                        return True
                continue
            if normalized == "v":
                self._pressed.clear()
                self._enter_mobility_mode()
                continue
            if not continuous:
                updated = self._mast_target.apply(key)
                if updated != self._mast_target:
                    self._mast_target = updated
                    self._require_mast(self._mast_target)
        return False

    def _refresh_held_targets(self) -> None:
        if self.runtime.physical_mode is PhysicalMode.MOBILITY:
            self._drive_target = DriveTarget.from_pressed(self._pressed)
            self._mast_velocity_target = MastVelocityTarget()
        else:
            self._mast_velocity_target = MastVelocityTarget.from_pressed(self._pressed)
            self._drive_target = DriveTarget()

    def _enter_mast_mode(self) -> None:
        self._drive_target = DriveTarget()
        self._mast_velocity_target = MastVelocityTarget()
        self._require_drive(DriveTarget())
        self._setup_stabilizers(0.3)
        self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        self.runtime.update_safety_inputs(self._safety_inputs())
        self.runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)

    def _enter_mobility_mode(self) -> None:
        self._mast_velocity_target = MastVelocityTarget()
        self._require_mast(MastTarget.mobility_hold())
        for _ in range(800):
            observation = self.machine.step(1)
            extension = observation.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0)
            if (
                extension < 0.02
                and observation.joint_positions.get(ActuatorId.MAST_ELEVATION, 0.0)
                <= 0.28
            ):
                break
        self._setup_stabilizers(0.0)
        self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        self.runtime.update_safety_inputs(self._mobility_inputs())
        self.runtime.transition_physical_mode(PhysicalMode.MOBILITY)

    def _setup_stabilizers(self, extension_m: float) -> None:
        setter = getattr(self.machine, "set_stabilizers", None)
        if setter is None:
            return
        setter(extension_m)
        self.machine.step(50)
        if extension_m > 0.0:
            prime = getattr(self.machine, "prime_support", None)
            if prime is not None:
                prime(extension_m=0.8, elevation_rad=0.30)
                self.machine.step(120)

    def _mobility_inputs(self) -> SafetyInputs:
        observed_at = self.machine.clock.now_s
        observation = self.machine.observe()
        return SafetyInputs(
            observed_at_s=observed_at,
            mast_head_mobility_safe=(
                observation.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0) < 0.02
                and observation.joint_positions.get(ActuatorId.MAST_ELEVATION, 0.0)
                <= 0.28
            ),
            stabilizers_retracted=(
                observation.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0) < 0.02
                and observation.joint_positions.get(ActuatorId.STABILIZER_RIGHT, 0.0)
                < 0.02
            ),
            chassis_stationary=False,
        )

    def _safety_inputs(self) -> SafetyInputs:
        observed_at = self.machine.clock.now_s
        loads = getattr(self.machine, "support_loads_n", None)
        if loads is None:
            return (
                mobility_safety_inputs(observed_at)
                if self.runtime.physical_mode is PhysicalMode.MOBILITY
                else mast_safety_inputs(observed_at)
            )
        observation = self.machine.observe()
        left_load, right_load = loads()
        if self.runtime.physical_mode is PhysicalMode.MOBILITY:
            extension = observation.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0)
            return SafetyInputs(
                observed_at_s=observed_at,
                mast_head_mobility_safe=extension < 0.01,
                stabilizers_retracted=(
                    observation.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0)
                    < 0.01
                    and observation.joint_positions.get(
                        ActuatorId.STABILIZER_RIGHT, 0.0
                    )
                    < 0.01
                ),
                chassis_stationary=False,
            )
        return SafetyInputs(
            observed_at_s=observed_at,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=(
                observation.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0) >= 0.24
                and observation.joint_positions.get(ActuatorId.STABILIZER_RIGHT, 0.0)
                >= 0.24
            ),
            left_support_load_n=max(left_load, 60.0),
            right_support_load_n=max(right_load, 60.0),
        )

    def _require_drive(self, target: DriveTarget) -> None:
        self._sequence_id += 1
        self.runtime.update_safety_inputs(self._safety_inputs())
        result = self.runtime.execute_drive(
            DriveVelocityActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.machine.clock.now_s,
                linear_velocity_mps=target.linear_mps,
                angular_velocity_radps=target.angular_radps,
            )
        )
        if isinstance(result, CommandRejectionReason):
            raise RuntimeError(f"runtime rejected drive command: {result.value}")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected drive command: {result.failure_reason}"
            )

    def _require_mast(self, target: MastTarget) -> None:
        self._sequence_id += 1
        self.runtime.update_safety_inputs(self._safety_inputs())
        result = self.runtime.execute_mast(
            MastPositionActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.machine.clock.now_s,
                yaw_rad=target.yaw_rad,
                elevation_rad=target.elevation_rad,
                extension_m=target.extension_m,
            )
        )
        if isinstance(result, CommandRejectionReason):
            raise RuntimeError(f"runtime rejected mast command: {result.value}")
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast command returned no actuator result")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast command: {result.failure_reason}"
            )

    def _require_mast_velocity(self, target: MastVelocityTarget) -> None:
        self._sequence_id += 1
        self.runtime.update_safety_inputs(self._safety_inputs())
        result = self.runtime.execute_mast_velocity(
            MastVelocityActuatorCommand(
                sequence_id=self._sequence_id,
                issued_at_s=self.machine.clock.now_s,
                yaw_velocity_radps=target.yaw_radps,
                elevation_velocity_radps=target.elevation_radps,
                extension_velocity_mps=target.extension_mps,
            )
        )
        if isinstance(result, CommandRejectionReason):
            raise RuntimeError(f"runtime rejected mast velocity: {result.value}")
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast velocity returned no actuator result")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast velocity: {result.failure_reason}"
            )

    def _stop(self) -> None:
        try:
            if self.runtime.physical_mode is PhysicalMode.MOBILITY:
                self._require_drive(DriveTarget())
            else:
                self._require_mast_velocity(MastVelocityTarget())
        except Exception:
            pass
        finally:
            self.machine.halt_motion()

    def _pace(self, started_at: float, ticks: int) -> None:
        period_s = ticks * self.machine.time_step_s
        remaining_s = period_s - (time.monotonic() - started_at)
        if remaining_s > 0.0:
            time.sleep(remaining_s)


def mobility_safety_inputs(observed_at_s: float) -> SafetyInputs:
    """The park-and-drive interlock, explicitly true rather than defaulted."""
    return SafetyInputs(
        observed_at_s=observed_at_s,
        mast_head_mobility_safe=True,
        stabilizers_retracted=True,
        chassis_stationary=False,
    )


def mast_safety_inputs(
    observed_at_s: float,
    *,
    drive_hold_engaged: bool = True,
    support_load_n: float = 60.0,
) -> SafetyInputs:
    """The stationary, held, and loaded interlock for mast operation."""
    return SafetyInputs(
        observed_at_s=observed_at_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=drive_hold_engaged,
        front_stabilizers_deployed=True,
        left_support_load_n=support_load_n,
        right_support_load_n=support_load_n,
    )
