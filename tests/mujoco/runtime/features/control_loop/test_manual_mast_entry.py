"""Mast entry deploys the supports over many presented control ticks."""

from __future__ import annotations

import pytest

from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.manual_loop import (
    ManualDriveLoop,
    ScriptedInput,
    mobility_safety_inputs,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_MAST_EXTENSION_MPS,
    SUPPORT_PRELOAD_EXTENSION_M,
)
from robot_cleaner.runtime.features.control_loop.models.runtime_snapshot import (
    SafetyInputs,
)
from robot_cleaner.simulation.models import (
    ActuatorId,
    SimulationRuntimeStateSnapshot,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.models import CONTROL_TICK_S


class _EntryTrace:
    """Record one row per presented control tick during mast entry."""

    def __init__(self, runtime: RuntimeController) -> None:
        self._runtime = runtime
        self.modes: list[str] = []
        self.extension_m: list[float] = []
        self.stabilizer_m: list[float] = []
        self.moving: list[bool] = []

    def __call__(self, tick: int, snapshot: SimulationRuntimeStateSnapshot) -> None:
        del tick
        self.modes.append(self._runtime.physical_mode.value)
        self.extension_m.append(
            snapshot.joint_positions.get(ActuatorId.MAST_EXTENSION, 0.0)
        )
        self.stabilizer_m.append(
            snapshot.joint_positions.get(ActuatorId.STABILIZER_LEFT, 0.0)
        )
        self.moving.append(self._runtime.motion_active)


def test_mast_entry_and_return_are_paced_over_many_presented_ticks() -> None:
    machine = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16),
    )
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    trace = _EntryTrace(runtime)
    loop = ManualDriveLoop(
        runtime=runtime,
        machine=machine,
        real_time_pacing=False,
        on_tick=trace,
    )
    schedule = ScriptedInput(
        ((0, ("m",)), (1, ()), (500, ("v",)), (501, ()), (2000, ()))
    )

    loop.run(schedule, scripted=schedule, maximum_ticks=1100)

    deployed = trace.modes.index("MAST_OPERATION")
    # 0.30 m of outrigger at 0.12 m/s and 0.8 m of telescope at 0.6 m/s.
    assert deployed > 300
    assert trace.modes[deployed - 1] == "STABILIZING"
    assert trace.stabilizer_m[deployed - 1] == pytest.approx(0.30, abs=0.02)
    assert trace.extension_m[deployed - 1] == pytest.approx(
        SUPPORT_PRELOAD_EXTENSION_M, abs=0.10
    )
    # Every step is presented, and the telescope never jumps more than one
    # control tick of the declared extension rate on the way up.
    assert len(trace.modes) == 1100
    # The measured joint may catch up on the ramp within a fraction of a tick;
    # a real jump is orders of magnitude larger than the ramp itself.
    maximum_step = 1.10 * MAXIMUM_MAST_EXTENSION_MPS * CONTROL_TICK_S
    for previous, current in zip(
        trace.extension_m[: deployed - 1],
        trace.extension_m[1:deployed],
        strict=True,
    ):
        # A fraction of one tick's ramp is the solver's rounding, not a jump.
        assert abs(current - previous) <= maximum_step + 1.0e-4

    # The return walks the mast down and then retracts the outriggers.
    assert trace.modes[-1] == "MOBILITY"
    assert trace.extension_m[-1] == pytest.approx(0.0, abs=0.03)
    assert trace.stabilizer_m[-1] == pytest.approx(0.0, abs=0.03)
    assert trace.modes.count("STABILIZING") >= 2 * 250
    machine.close()


def test_a_refused_mast_entry_leaves_the_machine_in_stabilizing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A measured tilt above the bound refuses entry; it must not crash the loop."""
    machine = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16),
    )
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    loop = ManualDriveLoop(runtime=runtime, machine=machine, real_time_pacing=False)
    unsafe = SafetyInputs(
        observed_at_s=machine.clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=60.0,
        right_support_load_n=60.0,
        tilt_roll_rad=0.2,
        tilt_pitch_rad=0.0,
        tilt_observed_at_s=machine.clock.now_s,
    )
    monkeypatch.setattr(loop, "_safety_inputs", lambda: unsafe)

    loop._complete_mast_entry()  # noqa: SLF001 - asserts the refusal path

    assert runtime.physical_mode is PhysicalMode.STABILIZING
    machine.close()


def test_a_refused_entry_holds_in_stabilizing_instead_of_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The gate authorizes no mast command there, and holding is not a failure."""
    machine = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16),
    )
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    loop = ManualDriveLoop(runtime=runtime, machine=machine, real_time_pacing=False)
    monkeypatch.setattr(loop, "_safety_inputs", lambda: _unsafe_tilt_inputs(machine))

    loop._complete_mast_entry()  # noqa: SLF001 - asserts the refusal path
    schedule = ScriptedInput(((0, ()), (40, ())))

    ticks = loop.run(schedule, scripted=schedule, maximum_ticks=40)

    assert ticks == 40
    assert runtime.physical_mode is PhysicalMode.STABILIZING
    machine.close()


def test_the_technician_returns_to_mobility_from_a_refused_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`V` has to work where a refusal leaves the technician, or it is a trap."""
    machine = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16),
    )
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    runtime.transition_physical_mode(PhysicalMode.STABILIZING)
    machine.set_stabilizers(0.30)
    loop = ManualDriveLoop(runtime=runtime, machine=machine, real_time_pacing=False)
    monkeypatch.setattr(loop, "_safety_inputs", lambda: _unsafe_tilt_inputs(machine))
    loop._complete_mast_entry()  # noqa: SLF001 - asserts the refusal path
    # The tilt was the reviewer's shove; once it is over the machine measures its
    # own support again, which is what the return has to satisfy.
    monkeypatch.undo()

    schedule = ScriptedInput(((0, ()), (1, ("v",)), (2, ()), (4000, ())))
    loop.run(schedule, scripted=schedule, maximum_ticks=1500)

    assert runtime.physical_mode is PhysicalMode.MOBILITY
    measured = machine.observe().joint_positions
    assert measured.get(ActuatorId.STABILIZER_LEFT, 1.0) == pytest.approx(0.0, abs=0.02)
    machine.close()


def _unsafe_tilt_inputs(machine: MuJoCoBackend) -> SafetyInputs:
    """Return a safety input set whose measured tilt refuses mast operation."""
    return SafetyInputs(
        observed_at_s=machine.clock.now_s,
        mast_head_mobility_safe=False,
        stabilizers_retracted=False,
        chassis_stationary=True,
        drive_hold_engaged=True,
        front_stabilizers_deployed=True,
        left_support_load_n=60.0,
        right_support_load_n=60.0,
        tilt_roll_rad=0.2,
        tilt_pitch_rad=0.0,
        tilt_observed_at_s=machine.clock.now_s,
    )


def _mode(runtime: RuntimeController) -> PhysicalMode:
    """Read the mode afresh, so a narrowed assertion cannot pin the type."""
    return runtime.physical_mode


def _flat_machine() -> tuple[MuJoCoBackend, RuntimeController]:
    machine = build_mujoco_backend(
        seed=801,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16),
    )
    runtime = RuntimeController(
        simulator_backend=machine,
        clock=machine.clock,
        safety_inputs=mobility_safety_inputs(machine.clock.now_s),
    )
    runtime.persist_run_seed(machine.seed)
    runtime.boot_complete()
    runtime.enable_manual()
    runtime.enter_mobility()
    return machine, runtime


def test_space_stops_the_machine_in_mobility() -> None:
    """The stop key is the stop key until the mast owns the machine."""
    machine, runtime = _flat_machine()
    trace = _EntryTrace(runtime)
    loop = ManualDriveLoop(
        runtime=runtime, machine=machine, real_time_pacing=False, on_tick=trace
    )
    schedule = ScriptedInput(((0, ("w",)), (100, ("w", " ")), (140, ()), (400, ())))

    loop.run(schedule, scripted=schedule, maximum_ticks=400)

    assert trace.moving[90] is True
    assert trace.moving[120] is False
    assert runtime.physical_mode is PhysicalMode.MOBILITY
    machine.close()


def test_the_manual_entry_anchors_the_base_and_brakes_the_wheels() -> None:
    """A mast on an unanchored base moves the machine it is standing on."""
    machine, runtime = _flat_machine()
    loop = ManualDriveLoop(runtime=runtime, machine=machine, real_time_pacing=False)
    anchor = int(machine.mechanism.equality("outrigger_anchor").id)
    wheels = tuple(machine.binding.wheel_dof_addresses.values())
    assert machine.data.eq_active[anchor] == 0

    entry = ScriptedInput(((0, ("m",)), (1, ()), (700, ())))
    loop.run(entry, scripted=entry, maximum_ticks=600)

    assert runtime.physical_mode is PhysicalMode.MAST_OPERATION
    assert machine.data.eq_active[anchor] == 1
    assert all(machine.mechanism.dof_damping[address] > 100.0 for address in wheels)

    back = ScriptedInput(((0, ("v",)), (1, ()), (3000, ())))
    loop.run(back, scripted=back, maximum_ticks=1600)

    assert _mode(runtime) is PhysicalMode.MOBILITY
    assert machine.data.eq_active[anchor] == 0
    assert all(machine.mechanism.dof_damping[address] == 0.0 for address in wheels)
    machine.close()


def test_a_mast_command_refused_for_the_supports_holds_in_stabilizing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unloaded pad mid-move stops the jog; it does not end the episode."""
    machine, runtime = _flat_machine()
    trace = _EntryTrace(runtime)
    loop = ManualDriveLoop(
        runtime=runtime, machine=machine, real_time_pacing=False, on_tick=trace
    )
    measured = loop._safety_inputs  # noqa: SLF001 - wraps the real measurement

    def unloaded_after_entry() -> SafetyInputs:
        inputs = measured()
        if (
            runtime.physical_mode is PhysicalMode.MAST_OPERATION
            and machine.clock.now_s > 6.0
        ):
            return inputs.model_copy(
                update={"left_support_load_n": 10.0, "right_support_load_n": 10.0}
            )
        return inputs

    monkeypatch.setattr(loop, "_safety_inputs", unloaded_after_entry)
    schedule = ScriptedInput(((0, ("m",)), (1, ("w",)), (2000, ())))

    loop.run(schedule, scripted=schedule, maximum_ticks=900)

    entered = trace.modes.index("MAST_OPERATION")
    assert trace.modes[entered - 1] == "STABILIZING"
    assert runtime.physical_mode is PhysicalMode.STABILIZING
    machine.close()


class _BrushTrace:
    """Record the brush face position at every presented control tick."""

    def __init__(self, machine: MuJoCoBackend) -> None:
        self._machine = machine
        self.positions: list[tuple[float, float, float]] = []

    def __call__(self, tick: int, snapshot: SimulationRuntimeStateSnapshot) -> None:
        del tick, snapshot
        centre = self._machine.brush_center_world_frame()
        self.positions.append((float(centre[0]), float(centre[1]), float(centre[2])))


def test_the_drive_keys_move_the_brush_through_space() -> None:
    """Held keys name a direction in space, not an actuator to turn."""
    machine, runtime = _flat_machine()
    trace = _BrushTrace(machine)
    loop = ManualDriveLoop(
        runtime=runtime, machine=machine, real_time_pacing=False, on_tick=trace
    )
    schedule = ScriptedInput(
        (
            (0, ("m",)),
            (1, ()),
            (500, ("w",)),
            (600, ()),
            (601, (" ",)),
            (700, ()),
            (701, ()),
        )
    )

    loop.run(schedule, scripted=schedule, maximum_ticks=760)

    risen = trace.positions[599]
    before_rise = trace.positions[499]
    assert risen[2] - before_rise[2] > 0.05
    assert abs(risen[0] - before_rise[0]) < 0.05
    assert abs(risen[1] - before_rise[1]) < 0.05

    advanced = trace.positions[699]
    before_advance = trace.positions[600]
    assert advanced[0] - before_advance[0] > 0.02
    assert abs(advanced[2] - before_advance[2]) < 0.05
    machine.close()
