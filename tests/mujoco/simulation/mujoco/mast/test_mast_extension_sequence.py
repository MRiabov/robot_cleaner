"""The telescope spends its sections in order even when the tip is blocked."""

from __future__ import annotations

from math import cos, sin

import pytest

from robot_cleaner.policy.features.cleaning.window.cleaning import (
    WindowTargetSet,
    build_window_target,
)
from robot_cleaner.runtime.features.command_authorization.models.commands import (
    MastPositionActuatorCommand,
    MastVelocityActuatorCommand,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_MAST_EXTENSION_MPS,
)
from robot_cleaner.simulation.hardware_definition.kinematics import (
    MAST_LEAD_EXTENSION_M,
)
from robot_cleaner.simulation.models import ActuatorId
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.models import (
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_PER_SECTION_MAX_M,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

WINDOW_ID = "house.window.front.centre-east"
SEED = 801
# The approach spawn at zero stand-off puts the raised mast tip under the front
# roof's gutter and soffit, which is the blocker the review found.
ELEVATION_RAD = 0.26
COMMANDED_EXTENSION_M = 5.0
RAMP_TICKS = 1200


def _spawn_for(
    target: WindowTargetSet, scene: ResidentialSceneSpec, standoff_m: float
) -> MuJoCoSpawn:
    base_x = target.approach_x_m + cos(target.heading_rad) * standoff_m
    base_y = target.approach_y_m + sin(target.heading_rad) * standoff_m
    return MuJoCoSpawn.in_front_of_window(
        x_m=target.approach_x_m,
        y_m=target.approach_y_m,
        ground_z_m=scene.terrain.height_at_m(base_x, base_y),
        heading_rad=target.heading_rad,
        standoff_m=standoff_m,
        mast_extension_m=0.0,
        mast_elevation_rad=0.18,
    ).model_copy(update={"stabilizer_m": 0.0})


def _sections(backend: MuJoCoBackend) -> tuple[float, ...]:
    mechanism = backend.mechanism
    data = backend.data
    return tuple(
        float(data.qpos[int(mechanism.joint(name).qposadr[0])])
        for name in MAST_EXTENSION_JOINTS
    )


def _apply_mast_pose_and_settle(
    backend: MuJoCoBackend, *, elevation_rad: float, extension_m: float
) -> None:
    backend.set_stabilizers(0.3)
    backend.set_outrigger_anchor(True)
    backend.set_parking_brake(True)
    backend.step(100)
    backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=1,
            issued_at_s=backend.clock.now_s,
            yaw_rad=0.0,
            elevation_rad=elevation_rad,
            extension_m=extension_m,
        )
    )
    backend.step(RAMP_TICKS)


def test_a_blocked_tip_cannot_spend_the_lower_sections(
    scene_801: ResidentialSceneSpec,
) -> None:
    """The review's blocker holds the base section while the tip is short."""
    target = build_window_target(scene_801, WINDOW_ID)
    backend = build_mujoco_backend(
        scene=scene_801,
        spawn=_spawn_for(target, scene_801, 0.0),
        seed=SEED,
    )
    try:
        _apply_mast_pose_and_settle(
            backend,
            elevation_rad=ELEVATION_RAD,
            extension_m=COMMANDED_EXTENSION_M,
        )
        base, section_2, section_3, tip = _sections(backend)
        assert tip < MAST_EXTENSION_PER_SECTION_MAX_M - 0.05
        assert section_2 == pytest.approx(MAST_EXTENSION_PER_SECTION_MAX_M, abs=0.02)
        assert section_3 == pytest.approx(MAST_EXTENSION_PER_SECTION_MAX_M, abs=0.02)
        # Without the gate the base ran to its own 1.25 m stop while the tip was
        # held short; only the travel needed to bring the tip to the soffit is
        # allowed here.
        assert base < 0.5 * MAST_EXTENSION_PER_SECTION_MAX_M
    finally:
        backend.close()


def test_an_unblocked_telescope_spends_every_section() -> None:
    """The gate must not stall an extension that has nothing in its way."""
    backend = build_mujoco_backend(
        seed=SEED,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=0.16, stabilizer_m=0.3),
    )
    try:
        _apply_mast_pose_and_settle(
            backend, elevation_rad=0.35, extension_m=COMMANDED_EXTENSION_M
        )
        snapshot = backend.observe()
        assert snapshot.joint_positions[ActuatorId.MAST_EXTENSION] == (
            pytest.approx(COMMANDED_EXTENSION_M, abs=0.02)
        )
        for section in _sections(backend):
            assert section == pytest.approx(MAST_EXTENSION_PER_SECTION_MAX_M, abs=0.02)
    finally:
        backend.close()


def _velocity(backend: MuJoCoBackend, extension_mps: float, sequence_id: int) -> None:
    backend.execute_mast_velocity(
        MastVelocityActuatorCommand(
            sequence_id=sequence_id,
            issued_at_s=backend.clock.now_s,
            yaw_velocity_radps=0.0,
            elevation_velocity_radps=0.0,
            extension_velocity_mps=extension_mps,
        )
    )


def test_a_blocked_extension_stops_at_the_lead_and_reverses(
    scene_801: ResidentialSceneSpec,
) -> None:
    """The review's 5 s of `Ctrl`: a held key cannot wind the command up."""
    target = build_window_target(scene_801, WINDOW_ID)
    backend = build_mujoco_backend(
        scene=scene_801,
        spawn=_spawn_for(target, scene_801, 0.0),
        seed=SEED,
    )
    try:
        _apply_mast_pose_and_settle(
            backend, elevation_rad=ELEVATION_RAD, extension_m=0.0
        )
        _velocity(backend, MAXIMUM_MAST_EXTENSION_MPS, sequence_id=2)
        backend.step(900)
        blocked = backend.observe()
        applied = blocked.mast_applied_pose
        assert applied is not None
        measured = blocked.joint_positions[ActuatorId.MAST_EXTENSION]
        assert applied[2] - measured <= MAST_LEAD_EXTENSION_M + 1.0e-6
        assert ActuatorId.MAST_EXTENSION in blocked.blocked_mast_axes
        assert not backend.mast_setpoint_reached()

        _velocity(backend, -MAXIMUM_MAST_EXTENSION_MPS, sequence_id=3)
        for ticks in range(1, 41):
            backend.step(1)
            after = backend.observe().joint_positions[ActuatorId.MAST_EXTENSION]
            if measured - after >= 0.001:
                break
        else:
            pytest.fail("the brush did not reverse within 0.4 s")
        assert measured - after >= 0.001
        assert ticks <= 3
        assert ActuatorId.MAST_EXTENSION not in backend.observe().blocked_mast_axes
    finally:
        backend.close()


def test_a_released_blocked_extension_stops_pressing_in_one_tick(
    scene_801: ResidentialSceneSpec,
) -> None:
    """Letting go of a held key drops the press instead of holding the lead."""
    target = build_window_target(scene_801, WINDOW_ID)
    backend = build_mujoco_backend(
        scene=scene_801,
        spawn=_spawn_for(target, scene_801, 0.0),
        seed=SEED,
    )
    try:
        _apply_mast_pose_and_settle(
            backend, elevation_rad=ELEVATION_RAD, extension_m=0.0
        )
        _velocity(backend, MAXIMUM_MAST_EXTENSION_MPS, sequence_id=2)
        backend.step(900)
        blocked = backend.observe()
        assert blocked.mast_applied_pose is not None
        assert ActuatorId.MAST_EXTENSION in blocked.blocked_mast_axes
        pressed = blocked.joint_positions[ActuatorId.MAST_EXTENSION]

        _velocity(backend, 0.0, sequence_id=3)
        released = backend.step(1)

        applied = released.mast_applied_pose
        measured = released.joint_positions[ActuatorId.MAST_EXTENSION]
        assert applied is not None
        # The yellow sphere returns to the brush and the press goes with it.
        assert applied[2] - measured <= 1.0e-3
        assert measured <= pressed + 1.0e-4
        assert ActuatorId.MAST_EXTENSION not in released.blocked_mast_axes
    finally:
        backend.close()
