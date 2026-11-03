"""The measured readout a live review reads and writes down.

Every value here is read from the running mechanism or from the runtime's own
decision, never written into the snapshot or the safety input. The readout exists
so the reviewer sees the same numbers the gate uses while the machine is driven,
instead of a script that reports a different set after the fact.
"""

from __future__ import annotations

from math import degrees
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.faults import (
    CommandRejectionReason,
)
from robot_cleaner.runtime.features.control_loop.manual_loop import (
    mobility_safety_inputs,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.models import ActuatorId
from robot_cleaner.simulation.mujoco.backend import MuJoCoBackend

# A machine that is still reads a few millimetres per second; the gate's own
# stationary input is supplied by the loop, and this bound only labels the
# readout.
_STATIONARY_SPEED_MPS = 0.01


class TiltReadout(BaseModel):
    """The measured chassis attitude, its sample time, and the gate's verdict."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    roll_rad: Annotated[float, Field(ge=-1.6, le=1.6)]
    pitch_rad: Annotated[float, Field(ge=-1.6, le=1.6)]
    observed_at_s: Annotated[float, Field(ge=0.0)] | None
    gate: str

    @property
    def summary(self) -> str:
        """One line a person can read off the window."""
        if self.observed_at_s is None:
            return f"tilt  no measurement  gate={self.gate}"
        return (
            f"tilt  roll={degrees(self.roll_rad):+6.2f} deg "
            f"pitch={degrees(self.pitch_rad):+6.2f} deg  gate={self.gate}"
        )


class LegReadout(BaseModel):
    """One front outrigger: its measured extension, load, and lock engagement.

    Both values are clamped at zero where they are read: the retracted stop is
    the joint's zero and the solver can resolve a fraction of a millimetre past
    it, and a contact normal force carries the same noise. A readout that
    refuses to format because the mechanism is a hair past its stop is a
    measurement bug, not a machine fault.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    extension_m: Annotated[float, Field(ge=0.0)]
    load_n: Annotated[float, Field(ge=0.0)]
    locked: bool


class ReviewMeasurement(BaseModel):
    """Everything one review report reads from the machine and the runtime."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    simulation_time_s: Annotated[float, Field(ge=0.0)]
    physical_mode: str
    workflow_state: str
    chassis_position_m: tuple[float, float, float]
    chassis_rise_m: float
    tilt: TiltReadout
    left: LegReadout
    right: LegReadout
    stabilizer_target_m: Annotated[float, Field(ge=0.0)]
    mast_yaw_rad: float
    mast_elevation_rad: float
    mast_extension_m: Annotated[float, Field(ge=0.0)]
    # [runtime ADR 04] How far the pose the servos chase leads the measured
    # joints, and which axes an obstruction is holding.
    mast_lead_yaw_rad: float
    mast_lead_elevation_rad: float
    mast_lead_extension_m: float
    blocked_mast_axes: tuple[str, ...]
    mast_ready: bool
    brush_position_m: tuple[float, float, float]
    brush_compression_m: float | None
    maximum_brush_compression_m: float | None
    engaged_tips: int
    faults: tuple[str, ...]

    def format_lines(self) -> tuple[str, ...]:
        """Return the report as short, fixed-width lines for a window."""
        compression = (
            "none"
            if self.brush_compression_m is None
            else f"{self.brush_compression_m * 1000.0:.2f} mm"
        )
        maximum = (
            "none"
            if self.maximum_brush_compression_m is None
            else f"{self.maximum_brush_compression_m * 1000.0:.2f} mm"
        )
        return (
            f"REVIEW  {self.physical_mode} / {self.workflow_state}  "
            f"t={self.simulation_time_s:6.2f}s",
            self.tilt.summary,
            f"base  x={self.chassis_position_m[0]:+.2f} "
            f"y={self.chassis_position_m[1]:+.2f} "
            f"rise={self.chassis_rise_m * 1000.0:+.1f} mm",
            f"legs  L={self.left.extension_m:.3f} m R={self.right.extension_m:.3f} m "
            f"target={self.stabilizer_target_m:.3f}  "
            f"lock={'engaged' if self.left.locked and self.right.locked else 'released'}",
            f"load  L={self.left.load_n:6.1f} N R={self.right.load_n:6.1f} N",
            f"mast  yaw={self.mast_yaw_rad:+.2f} elev={self.mast_elevation_rad:.3f} "
            f"ext={self.mast_extension_m:.3f}  "
            f"ready={'yes' if self.mast_ready else 'no'}",
            f"lead  yaw={self.mast_lead_yaw_rad:+.3f} "
            f"elev={self.mast_lead_elevation_rad:+.3f} "
            f"ext={self.mast_lead_extension_m:+.3f}  "
            f"blocked={','.join(self.blocked_mast_axes) or 'none'}",
            f"brush x={self.brush_position_m[0]:+.2f} "
            f"y={self.brush_position_m[1]:+.2f} "
            f"z={self.brush_position_m[2]:+.2f}  comp={compression} max={maximum} "
            f"tips={self.engaged_tips}",
            "faults " + (", ".join(self.faults) if self.faults else "none"),
        )


def measure(
    machine: MuJoCoBackend,
    runtime: RuntimeController,
    *,
    baseline_z_m: float,
) -> ReviewMeasurement:
    """Read one complete report from the running machine and its runtime."""
    snapshot = machine.observe()
    left_load_n, right_load_n = machine.support_loads_n()
    tilt = snapshot.chassis_tilt
    # The readout judges the measurement the machine has now, not the mode it
    # happens to be in: in mobility the runtime's own input is a mobility input
    # with no tilt, and reporting that as MISSING_TILT would blame the sensor for
    # a mode it is not in.
    safety = safety_input_for(machine, runtime)
    now_s = runtime.clock.now_s
    mast_yaw_rad = snapshot.joint_positions.get(ActuatorId.MAST_YAW, 0.0)
    mast_elevation_rad = snapshot.joint_positions.get(ActuatorId.MAST_ELEVATION, 0.0)
    mast_extension_m = max(
        0.0, snapshot.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0)
    )
    applied = snapshot.mast_applied_pose
    rejection: CommandRejectionReason | None = runtime.safety_gate.tilt_rejection(
        safety, now_s
    )
    # Without a measurement the gate has nothing to accept, so the readout says
    # so instead of printing a level attitude the machine did not measure.
    gate = (
        "MISSING_TILT"
        if tilt is None
        else "OK"
        if rejection is None
        else rejection.value
    )
    return ReviewMeasurement(
        simulation_time_s=now_s,
        physical_mode=runtime.physical_mode.value,
        workflow_state=runtime.workflow_state.value,
        chassis_position_m=(
            float(snapshot.chassis_position_m[0]),
            float(snapshot.chassis_position_m[1]),
            float(snapshot.chassis_position_m[2]),
        ),
        chassis_rise_m=float(snapshot.chassis_position_m[2]) - baseline_z_m,
        tilt=TiltReadout(
            roll_rad=0.0 if tilt is None else tilt.roll_rad,
            pitch_rad=0.0 if tilt is None else tilt.pitch_rad,
            observed_at_s=None if tilt is None else tilt.observed_at_s,
            gate=gate,
        ),
        left=LegReadout(
            extension_m=max(
                0.0, snapshot.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0)
            ),
            load_n=max(0.0, left_load_n),
            locked=machine.outrigger_lock.engaged,
        ),
        right=LegReadout(
            extension_m=max(
                0.0, snapshot.joint_positions.get(ActuatorId.STABILIZER_RIGHT, 0.0)
            ),
            load_n=max(0.0, right_load_n),
            locked=machine.outrigger_lock.engaged,
        ),
        stabilizer_target_m=machine.stabilizer_target_m,
        mast_yaw_rad=mast_yaw_rad,
        mast_elevation_rad=mast_elevation_rad,
        mast_extension_m=mast_extension_m,
        mast_lead_yaw_rad=(0.0 if applied is None else applied[0] - mast_yaw_rad),
        mast_lead_elevation_rad=(
            0.0 if applied is None else applied[1] - mast_elevation_rad
        ),
        mast_lead_extension_m=(
            0.0 if applied is None else applied[2] - mast_extension_m
        ),
        blocked_mast_axes=tuple(axis.value for axis in snapshot.blocked_mast_axes),
        mast_ready=runtime.safety_gate.mast_preconditions_met(
            safety, simulation_time_s=now_s
        ),
        brush_position_m=_brush_position(machine),
        brush_compression_m=snapshot.brush_compression_m,
        maximum_brush_compression_m=snapshot.maximum_brush_compression_m,
        engaged_tips=machine.engaged_tip_count(),
        faults=tuple(fault.code.value for fault in machine.faults),
    )


def _brush_position(machine: MuJoCoBackend) -> tuple[float, float, float]:
    """Return where the brush face centre is, in the world frame."""
    centre = machine.brush_center_world_frame()
    return (float(centre[0]), float(centre[1]), float(centre[2]))


def mobility_runtime(machine: MuJoCoBackend) -> RuntimeController:
    """Return a fresh runtime at the machine's spawn, in mobility.

    A placement review action moves the base and restarts the machine's clock, so
    the runtime that guarded the previous pose is replaced instead of reused
    with a stale timestamp.
    """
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


def safety_input_for(
    machine: MuJoCoBackend, runtime: RuntimeController
) -> SafetyInputs:
    """Build the safety input the review would supply from the measurement.

    The manual loop already supplies this every tick; the builder exists for a
    headless action that has to authorize an actuator command before the next tick.
    """
    snapshot = machine.observe()
    left_load_n, right_load_n = machine.support_loads_n()
    tilt = snapshot.chassis_tilt
    stations = snapshot.joint_positions
    speed = float(
        (snapshot.chassis_velocity[0] ** 2 + snapshot.chassis_velocity[1] ** 2) ** 0.5
    )
    return SafetyInputs(
        observed_at_s=runtime.clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=speed < _STATIONARY_SPEED_MPS,
        drive_hold_engaged=True,
        front_stabilizers_deployed=(
            stations.get(ActuatorId.STABILIZER_LEFT, 0.0) >= 0.24
            and stations.get(ActuatorId.STABILIZER_RIGHT, 0.0) >= 0.24
        ),
        left_support_load_n=left_load_n,
        right_support_load_n=right_load_n,
        tilt_roll_rad=0.0 if tilt is None else tilt.roll_rad,
        tilt_pitch_rad=0.0 if tilt is None else tilt.pitch_rad,
        tilt_observed_at_s=None if tilt is None else tilt.observed_at_s,
    )
