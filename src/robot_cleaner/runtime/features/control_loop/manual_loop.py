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
    ActuatorCommandResult,
    ActuatorCommandResultStatus,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.contract.clock import SimulationClock
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ENTRY_ELEVATION_RAD,
    MOBILITY_HOLD_ELEVATION_RAD,
    DriveTarget,
    ManualInputEvent,
    MastRetraction,
    MastTarget,
    MastVelocityTarget,
    SupportDeployment,
    SupportDeploymentPose,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationFault,
    SimulationRuntimeStateSnapshot,
)

logger = structlog.get_logger(__name__)

# Every key that jogs a mast axis, so one press cancels a walk to the home pose.
MAST_KEY_NAMES = frozenset(
    {"w", "s", "a", "d", "j", "l", "i", "k", "u", "o", " ", "control"}
)

# A refusal that means "the machine is safe but this is not allowed right now",
# as opposed to an actuator command that was never addressed to this runtime.
# The first is a hold; the second is a programming error and must not be
# swallowed.
# The brush is moved through space, not through the joints: a held key asks the
# brush face to travel at this speed. Depth is slower because it is the
# direction that presses the bristles into a pane.
BRUSH_JOG_SPEED_MPS = 0.20
BRUSH_PRESS_SPEED_MPS = 0.10

SAFETY_REFUSALS = frozenset(
    {
        CommandRejectionReason.MISSING_SAFETY_INPUTS,
        CommandRejectionReason.STALE_SAFETY_INPUTS,
        CommandRejectionReason.FRESHNESS_BOUND_EXPIRED,
        CommandRejectionReason.MISSING_TILT,
        CommandRejectionReason.STALE_TILT,
        CommandRejectionReason.UNSAFE_TILT,
        CommandRejectionReason.DRIVE_PRECONDITION_FAILED,
        CommandRejectionReason.MAST_PRECONDITION_FAILED,
    }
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


class SteppableBackend(Protocol):
    """The step and observe calls the loop needs beyond the runtime port."""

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
    """A fixed held-key schedule expressed in control ticks.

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
    """The one manual loop: read input, authorize, step, pace, write."""

    runtime: RuntimeController
    machine: SteppableBackend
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
    _deployment: SupportDeployment | None = field(default=None, init=False)
    _deployment_ticks: int = field(default=0, init=False)
    _retraction: MastRetraction | None = field(default=None, init=False)
    _retraction_ticks: int = field(default=0, init=False)
    _straighten: bool = field(default=False, init=False)
    _mast_home: MastTarget | None = field(default=None, init=False)
    _last_refusal: CommandRejectionReason | None = field(default=None, init=False)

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
                    if self._deployment is not None:
                        snapshot = self._step_deployment()
                    elif self._retraction is not None:
                        snapshot = self._step_retraction()
                    else:
                        self._send_mode_target(input_source.continuous)
                        snapshot = self.machine.step(self.ticks_per_control_tick)
                    tick += 1
                    if self.status is not None:
                        self.status(
                            self.runtime.physical_mode,
                            self._drive_target,
                            self._mast_velocity_target,
                            snapshot,
                        )
                    if self.on_tick is not None:
                        self.on_tick(tick, snapshot)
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
        """Apply one batch of key edges; return whether the field technician quit."""
        for event in events:
            key = event.key
            key_name = key.lower()
            if continuous:
                if event.pressed:
                    self._pressed.add(key_name)
                else:
                    self._pressed.discard(key_name)
                if not event.pressed:
                    continue
            if key_name in {"q", "\x1b"}:
                return True
            # `Space` is the stop key everywhere except mast operation, where it
            # extends the telescope; `X` stops there too.
            stops = key_name == "x" or (
                key == " "
                and (
                    not continuous
                    or self.runtime.physical_mode is not PhysicalMode.MAST_OPERATION
                )
            )
            if stops:
                self._pressed.clear()
                self._drive_target = DriveTarget()
                self._mast_velocity_target = MastVelocityTarget()
                self._straighten = False
                self._mast_home = None
                self.machine.halt_motion()
                continue
            if self._deployment is not None or self._retraction is not None:
                # The support sequence owns the machine until it completes;
                # every other key is read again once the mode settles.
                continue
            if self.runtime.physical_mode is PhysicalMode.MOBILITY:
                if key_name == "m":
                    self._pressed.clear()
                    self._enter_mast_mode()
                    continue
                if continuous and key_name == "c":
                    self._straighten = True
                    continue
                if not continuous:
                    self._drive_target, exit_requested = self._drive_target.apply(key)
                    if exit_requested:
                        return True
                continue
            if key_name == "v":
                self._pressed.clear()
                self._enter_mobility_mode()
                continue
            if self.runtime.physical_mode is PhysicalMode.STABILIZING:
                if continuous and key_name == "m":
                    # The supports are already deployed, so a retry re-reads the
                    # interlock instead of deploying them a second time.
                    self._pressed.clear()
                    self._complete_mast_entry()
                continue
            if continuous and key_name == "0":
                # Walk the mast to its home pose and hold it there until the
                # next mast key; a bounded pose actuator command is the safe one.
                self._pressed.clear()
                self._mast_home = MastTarget()
                continue
            if continuous:
                if key_name in MAST_KEY_NAMES:
                    self._mast_home = None
                continue
            if not continuous:
                updated = self._mast_target.apply(key)
                if updated != self._mast_target:
                    self._mast_target = updated
                    self._require_mast(self._mast_target)
        return False

    def _send_mode_target(self, continuous: bool) -> None:
        """Send the one actuator command the current mode authorizes.

        Mobility drives, mast operation jogs or walks to `home`, and every other
        mode holds. `STABILIZING` is the mode a refused mast entry leaves the
        machine in: the supports are deployed and the mast may not be commanded,
        so sending one is refused by the gate. That refusal is a safe outcome,
        not a loop failure, and the technician recovers with `v` or `m`.
        """
        mode = self.runtime.physical_mode
        if mode is PhysicalMode.MOBILITY:
            if continuous:
                self._refresh_drive_target()
            self._require_drive(self._drive_target)
            return
        if mode is not PhysicalMode.MAST_OPERATION:
            self._mast_velocity_target = MastVelocityTarget()
            return
        if continuous:
            self._refresh_mast_target()
        brush = self._brush_jog() if continuous else None
        if brush is not None:
            self._require_mast_velocity(
                MastVelocityTarget(
                    yaw_radps=brush[0],
                    elevation_radps=brush[1],
                    extension_mps=brush[2],
                )
            )
            return
        if self._mast_home is not None:
            self._require_mast(self._mast_home)
            return
        self._require_mast_velocity(self._mast_velocity_target)

    def _brush_jog(self) -> tuple[float, float, float] | None:
        """Return the mast rates that carry the brush through space, if it can.

        Mobility and mast operation are exclusive, so the drive keys carry the
        brush while the mast owns the machine: `W`/`S` forward and back, `A`/`D`
        left and right, `Space` up and control down. The adapter owns the
        forward kinematics, so the loop names a direction; an adapter without
        that ability falls back to the joint keys, which are the letters.
        """
        jog = getattr(self.machine, "brush_jog_velocity", None)
        if jog is None:
            return None
        forward = ("w" in self._pressed) - ("s" in self._pressed)
        left = ("a" in self._pressed) - ("d" in self._pressed)
        # `Space` is up and a control key is down, as on a controller where the
        # same pair jumps and crouches; the telescope is what the arm does to
        # get there, not what the key means.
        up = (" " in self._pressed) - ("control" in self._pressed)
        if not (up or left or forward):
            return None
        step = self.machine.time_step_s
        try:
            return jog(
                (
                    forward * BRUSH_PRESS_SPEED_MPS * step,
                    left * BRUSH_JOG_SPEED_MPS * step,
                    up * BRUSH_JOG_SPEED_MPS * step,
                )
            )
        except ValueError:
            # The forward kinematics need a measured attitude; without one the
            # adapter says so, and the joint keys still move the mast.
            return None

    def _refresh_drive_target(self) -> None:
        """Rebuild the drive target from the held keys, honouring `C`."""
        pressed = set(self._pressed)
        if self._straighten:
            if pressed & {"a", "d"}:
                self._straighten = False
            else:
                pressed -= {"a", "d"}
        self._drive_target = DriveTarget.from_pressed(pressed)
        self._mast_velocity_target = MastVelocityTarget()

    def _refresh_mast_target(self) -> None:
        """Rebuild the mast target from the held keys; `0` walks it home."""
        self._mast_velocity_target = MastVelocityTarget.from_pressed(self._pressed)
        self._drive_target = DriveTarget()

    def reset(self) -> None:
        """Drop every held key and target, as at the start of an episode."""
        self._pressed.clear()
        self._drive_target = DriveTarget()
        self._mast_target = MastTarget()
        self._mast_velocity_target = MastVelocityTarget()
        self._mast_home = None
        self._straighten = False
        self._last_refusal = None
        self._deployment = None
        self._deployment_ticks = 0
        self._retraction = None
        self._retraction_ticks = 0

    def _enter_mast_mode(self) -> None:
        self._drive_target = DriveTarget()
        self._mast_velocity_target = MastVelocityTarget()
        self._require_drive(DriveTarget())
        self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        self._start_mast_entry()

    def _hold_base(self, held: bool) -> None:
        """Anchor the chassis and brake the wheels, or release both.

        A free base creeps under the mast's moment, and the measured support
        load then falls under the interlock while the mast moves: the machine
        appears to move because it *did* move. The policy path anchors the base
        in `prepare_window_cleaning`; the manual path has to do the same or it
        is moving a mast on an unanchored machine.
        """
        anchor = getattr(self.machine, "set_outrigger_anchor", None)
        if anchor is not None:
            anchor(held)
        brake = getattr(self.machine, "set_parking_brake", None)
        if brake is not None:
            brake(held)

    def _start_mast_entry(self) -> None:
        """Begin the paced support deployment that precedes mast operation."""
        if getattr(self.machine, "set_stabilizers", None) is None:
            self._complete_mast_entry()
            return
        self._hold_base(True)
        measured = self.machine.observe().joint_positions
        self._deployment = SupportDeployment.planned(
            tick_s=self.machine.time_step_s,
            extension_m=measured.get(ActuatorId.MAST_EXTENSION, 0.0),
            elevation_rad=measured.get(
                ActuatorId.MAST_ELEVATION, MAST_ENTRY_ELEVATION_RAD
            ),
        )
        self._deployment_ticks = 0

    def _step_deployment(self) -> SimulationRuntimeStateSnapshot:
        """Advance one deployment tick and present it through the loop."""
        deployment = self._deployment
        if deployment is None:
            raise RuntimeError("no support deployment is in progress")
        self._deployment_ticks = min(
            deployment.total_ticks,
            self._deployment_ticks + self.ticks_per_control_tick,
        )
        self._apply_deployment_pose(deployment.pose_at(self._deployment_ticks))
        snapshot = self.machine.step(self.ticks_per_control_tick)
        if deployment.complete(self._deployment_ticks):
            self._complete_mast_entry()
        return snapshot

    def _apply_deployment_pose(self, pose: SupportDeploymentPose) -> None:
        setter = getattr(self.machine, "set_stabilizers", None)
        if setter is not None:
            setter(pose.stabilizer_m)
        if pose.preload is None:
            return
        prime = getattr(self.machine, "prime_support", None)
        if prime is not None:
            prime(
                extension_m=pose.preload.extension_m,
                elevation_rad=pose.preload.elevation_rad,
            )

    def _complete_mast_entry(self) -> None:
        self._deployment = None
        self._deployment_ticks = 0
        self.runtime.update_safety_inputs(self._safety_inputs())
        try:
            self.runtime.transition_physical_mode(PhysicalMode.MAST_OPERATION)
        except ValueError as error:
            # A refused entry is a safe outcome, not a crash: the supports stay
            # deployed in STABILIZING, and the field technician retracts with `v`.
            logger.warning(
                "manual.mast_entry_refused",
                simulation_time_s=self.runtime.clock.now_s,
                reason=str(error),
            )
            print(f"\nMast entry refused: {error}. Supports stay deployed; V retracts.")

    def _enter_mobility_mode(self) -> None:
        self._mast_velocity_target = MastVelocityTarget()
        self._mast_home = None
        if self.runtime.physical_mode is PhysicalMode.MAST_OPERATION:
            self._require_mast(MastTarget.mobility_hold())
        else:
            # A refused entry leaves the supports deployed in `STABILIZING`, and
            # the gate authorizes no mast actuator command there. The mast is still where
            # the preload left it, so the return is a setup action on the
            # mechanism, like the outrigger ramp that follows it.
            park = getattr(self.machine, "park_mast", None)
            if park is not None:
                park(elevation_rad=MOBILITY_HOLD_ELEVATION_RAD)
        measured = self.machine.observe().joint_positions
        self._retraction = MastRetraction.planned(
            tick_s=self.machine.time_step_s,
            extension_m=measured.get(ActuatorId.MAST_EXTENSION, 0.0),
            elevation_rad=measured.get(ActuatorId.MAST_ELEVATION, 0.0),
            stabilizer_m=measured.get(ActuatorId.STABILIZER_LEFT, 0.0),
        )
        self._retraction_ticks = 0

    def _step_retraction(self) -> SimulationRuntimeStateSnapshot:
        """Retract the mast and then the outriggers, one presented tick each."""
        retraction = self._retraction
        if retraction is None:
            raise RuntimeError("no mast retraction is in progress")
        self._retraction_ticks = min(
            retraction.total_ticks,
            self._retraction_ticks + self.ticks_per_control_tick,
        )
        if self._retraction_ticks <= retraction.mast_ticks:
            snapshot = self.machine.step(self.ticks_per_control_tick)
            if (
                self._retraction_ticks == retraction.mast_ticks
                and self.runtime.physical_mode is PhysicalMode.MAST_OPERATION
            ):
                # A return that starts from `STABILIZING` is already where this
                # step would put it, so the transition is only made from mast
                # operation; asking for it twice is not a valid transition.
                self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
            return snapshot
        stabilizer_elapsed = min(
            retraction.stabilizer_ticks,
            self._retraction_ticks - retraction.mast_ticks,
        )
        fraction = max(0.0, 1.0 - stabilizer_elapsed / retraction.stabilizer_ticks)
        setter = getattr(self.machine, "set_stabilizers", None)
        if setter is not None:
            setter(retraction.stabilizer_start_m * fraction)
        snapshot = self.machine.step(self.ticks_per_control_tick)
        if self._retraction_ticks >= retraction.total_ticks:
            self._complete_mobility_entry()
        return snapshot

    def _complete_mobility_entry(self) -> None:
        self._retraction = None
        self._retraction_ticks = 0
        self._hold_base(False)
        self.runtime.update_safety_inputs(self._mobility_inputs())
        self.runtime.transition_physical_mode(PhysicalMode.MOBILITY)

    def _mobility_inputs(self) -> SafetyInputs:
        observed_at = self.machine.clock.now_s
        snapshot = self.machine.observe()
        return SafetyInputs(
            observed_at_s=observed_at,
            mast_head_mobility_safe=(
                snapshot.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0) < 0.02
                and snapshot.joint_positions.get(ActuatorId.MAST_ELEVATION, 0.0) <= 0.28
            ),
            stabilizers_retracted=(
                snapshot.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0) < 0.02
                and snapshot.joint_positions.get(ActuatorId.STABILIZER_RIGHT, 0.0)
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
        snapshot = self.machine.observe()
        left_load, right_load = loads()
        if self.runtime.physical_mode is PhysicalMode.MOBILITY:
            return self._mobility_inputs()
        tilt = snapshot.chassis_tilt
        return SafetyInputs(
            observed_at_s=observed_at,
            mast_head_mobility_safe=False,
            stabilizers_retracted=False,
            chassis_stationary=True,
            drive_hold_engaged=True,
            front_stabilizers_deployed=(
                snapshot.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0) >= 0.24
                and snapshot.joint_positions.get(ActuatorId.STABILIZER_RIGHT, 0.0)
                >= 0.24
            ),
            left_support_load_n=left_load,
            right_support_load_n=right_load,
            tilt_roll_rad=0.0 if tilt is None else tilt.roll_rad,
            tilt_pitch_rad=0.0 if tilt is None else tilt.pitch_rad,
            tilt_observed_at_s=None if tilt is None else tilt.observed_at_s,
        )

    def _refuse(self, reason: CommandRejectionReason) -> None:
        """Hold on a safety refusal instead of raising through the loop.

        The mast shifts the centre of gravity and a pad can unload for a moment
        while it moves; the gate then refuses the next actuator command with a
        precondition reason. That is the machine saying "not now", so the loop
        stops jogging, names the reason once, and returns the deployed supports
        to the mode that expects no mast motion. `M` retries the entry and `V`
        retracts.
        """
        first = reason is not self._last_refusal
        self._last_refusal = reason
        self._pressed.clear()
        self._drive_target = DriveTarget()
        self._mast_velocity_target = MastVelocityTarget()
        self._mast_home = None
        if self.runtime.physical_mode is PhysicalMode.MAST_OPERATION:
            self.runtime.transition_physical_mode(PhysicalMode.STABILIZING)
        if first:
            logger.warning(
                "manual.actuator_command_refused",
                reason=reason.value,
                simulation_time_s=self.runtime.clock.now_s,
            )
            print(f"\nActuator command refused: {reason.value}. Holding.")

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
            if result in SAFETY_REFUSALS:
                self._refuse(result)
                return
            raise RuntimeError(
                f"runtime rejected drive actuator command: {result.value}"
            )
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected drive actuator command: {result.failure_reason}"
            )
        self._last_refusal = None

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
            if result in SAFETY_REFUSALS:
                self._refuse(result)
                return
            raise RuntimeError(
                f"runtime rejected mast actuator command: {result.value}"
            )
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast actuator command returned no actuator result")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast actuator command: {result.failure_reason}"
            )
        self._last_refusal = None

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
            if result in SAFETY_REFUSALS:
                self._refuse(result)
                return
            raise RuntimeError(f"runtime rejected mast velocity: {result.value}")
        if not isinstance(result, ActuatorCommandResult):
            raise RuntimeError("mast velocity returned no actuator result")
        if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
            raise RuntimeError(
                f"backend rejected mast velocity: {result.failure_reason}"
            )
        self._last_refusal = None

    def _stop(self) -> None:
        try:
            if self.runtime.physical_mode is PhysicalMode.MOBILITY:
                self._require_drive(DriveTarget())
            elif self.runtime.physical_mode is PhysicalMode.MAST_OPERATION:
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
