"""MJ-1a: the rear-driven pair moves the chassis and stops it through contact."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pytest

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    DriveVelocityActuatorCommand,
)
from robot_cleaner.simulation.models import SensorId
from robot_cleaner.simulation.mujoco.backend import build_mujoco_backend
from robot_cleaner.simulation.mujoco.models import DRIVEN_WHEEL_JOINTS

SEED = 41
WHEEL_CONTACTS = (
    SensorId.WHEEL_FRONT_LEFT_CONTACT,
    SensorId.WHEEL_FRONT_RIGHT_CONTACT,
    SensorId.WHEEL_REAR_LEFT_CONTACT,
    SensorId.WHEEL_REAR_RIGHT_CONTACT,
)
FORWARD_LINEAR_MPS = 0.20
FORWARD_TICKS = 200
CURVE_LINEAR_MPS = 0.15
CURVE_ANGULAR_RADPS = 0.30
CURVE_TICKS = 500
# The passive front caster's residual lateral force sets the envelope. The
# rounded tread contact measures 1.476 rad in 5.0 s; 1.4 is the accepted bound.
CURVE_HEADING_RAD = 1.4


@dataclass(frozen=True)
class DriveRun:
    """One measured case, including the contact readings on every tick."""

    start_position_m: tuple[float, float, float]
    end_position_m: tuple[float, float, float]
    start_quaternion_wxyz: tuple[float, float, float, float]
    end_quaternion_wxyz: tuple[float, float, float, float]
    end_velocity: tuple[float, float, float, float, float, float]
    minimum_wheel_contacts: int
    driven_wheel_contacts: bool
    chassis_contact: bool


def _yaw(quaternion: tuple[float, float, float, float]) -> float:
    w, x, y, z = quaternion
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def _run(linear_mps: float, angular_radps: float, ticks: int) -> DriveRun:
    backend = build_mujoco_backend(seed=SEED)
    start = backend.observe()
    backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=linear_mps,
            angular_velocity_radps=angular_radps,
        )
    )
    minimum_wheel_contacts = len(WHEEL_CONTACTS)
    driven_wheel_contacts = True
    chassis_contact = False
    for _ in range(ticks):
        snapshot = backend.step(1)
        minimum_wheel_contacts = min(
            minimum_wheel_contacts,
            sum(snapshot.contacts[sensor] for sensor in WHEEL_CONTACTS),
        )
        driven_wheel_contacts = driven_wheel_contacts and all(
            snapshot.contacts[sensor]
            for sensor in (
                SensorId.WHEEL_REAR_LEFT_CONTACT,
                SensorId.WHEEL_REAR_RIGHT_CONTACT,
            )
        )
        chassis_contact = chassis_contact or snapshot.contacts[SensorId.CHASSIS_CONTACT]
    end = backend.observe()
    backend.close()
    return DriveRun(
        start_position_m=start.chassis_position_m,
        end_position_m=end.chassis_position_m,
        start_quaternion_wxyz=start.chassis_quaternion_wxyz,
        end_quaternion_wxyz=end.chassis_quaternion_wxyz,
        end_velocity=end.chassis_velocity,
        minimum_wheel_contacts=minimum_wheel_contacts,
        driven_wheel_contacts=driven_wheel_contacts,
        chassis_contact=chassis_contact,
    )


def _displacement(run: DriveRun) -> tuple[float, float, float]:
    return (
        run.end_position_m[0] - run.start_position_m[0],
        run.end_position_m[1] - run.start_position_m[1],
        run.end_position_m[2] - run.start_position_m[2],
    )


def test_only_the_rear_pair_is_actuated() -> None:
    backend = build_mujoco_backend(seed=SEED)
    actuated = {
        backend.mechanism.actuator(index).name for index in range(backend.mechanism.nu)
    }
    assert set(DRIVEN_WHEEL_JOINTS) <= actuated
    assert not actuated & {"wheel_front_left", "wheel_front_right"}
    assert not actuated & {
        "wheel_front_left_swivel",
        "wheel_front_right_swivel",
    }
    backend.close()


def test_forward_travel_stays_inside_the_recorded_envelope() -> None:
    run = _run(FORWARD_LINEAR_MPS, 0.0, FORWARD_TICKS)
    dx, dy, _ = _displacement(run)
    heading = _yaw(run.end_quaternion_wxyz) - _yaw(run.start_quaternion_wxyz)

    assert 0.25 <= dx <= 0.55
    assert abs(dy) < 0.05
    assert abs(heading) < 0.10
    assert run.minimum_wheel_contacts >= 3
    assert run.driven_wheel_contacts
    assert not run.chassis_contact


def test_reverse_travel_is_within_a_quarter_of_forward() -> None:
    forward = _run(FORWARD_LINEAR_MPS, 0.0, FORWARD_TICKS)
    reverse = _run(-FORWARD_LINEAR_MPS, 0.0, FORWARD_TICKS)
    forward_dx, _, _ = _displacement(forward)
    reverse_dx, reverse_dy, _ = _displacement(reverse)
    heading = _yaw(reverse.end_quaternion_wxyz) - _yaw(reverse.start_quaternion_wxyz)

    assert reverse_dx < 0.0
    assert abs(reverse_dx) == pytest.approx(forward_dx, rel=0.25)
    assert abs(reverse_dy) < 0.05
    assert abs(heading) < 0.10
    assert reverse.minimum_wheel_contacts >= 3
    assert reverse.driven_wheel_contacts
    assert not reverse.chassis_contact


def test_a_curve_turns_the_matching_way() -> None:
    for angular in (CURVE_ANGULAR_RADPS, -CURVE_ANGULAR_RADPS):
        run = _run(CURVE_LINEAR_MPS, angular, CURVE_TICKS)
        dx, dy, _ = _displacement(run)
        heading = _yaw(run.end_quaternion_wxyz) - _yaw(run.start_quaternion_wxyz)

        assert math.copysign(1.0, heading) == math.copysign(1.0, angular)
        assert abs(heading) >= CURVE_HEADING_RAD
        assert math.hypot(dx, dy) >= 0.15
        assert run.minimum_wheel_contacts >= 3
        assert run.driven_wheel_contacts
        assert not run.chassis_contact


def test_zero_targets_stop_within_a_second() -> None:
    backend = build_mujoco_backend(seed=SEED)
    backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=1,
            issued_at_s=0.0,
            linear_velocity_mps=FORWARD_LINEAR_MPS,
            angular_velocity_radps=0.0,
        )
    )
    backend.step(100)
    released = backend.observe()
    backend.execute_drive(
        DriveVelocityActuatorCommand(
            sequence_id=2,
            issued_at_s=backend.clock.now_s,
            linear_velocity_mps=0.0,
            angular_velocity_radps=0.0,
        )
    )
    stopped = backend.step(100)
    backend.close()

    speed = math.hypot(*stopped.chassis_velocity[:2])
    travel = math.dist(stopped.chassis_position_m, released.chassis_position_m)
    assert speed < 0.02
    assert travel < 0.10


def test_a_repeated_run_reproduces_the_planar_pose() -> None:
    first = _run(FORWARD_LINEAR_MPS, 0.0, FORWARD_TICKS)
    second = _run(FORWARD_LINEAR_MPS, 0.0, FORWARD_TICKS)

    assert first.end_position_m[0] == pytest.approx(
        second.end_position_m[0], abs=1.0e-4
    )
    assert first.end_position_m[1] == pytest.approx(
        second.end_position_m[1], abs=1.0e-4
    )
    assert _yaw(first.end_quaternion_wxyz) == pytest.approx(
        _yaw(second.end_quaternion_wxyz), abs=1.0e-4
    )
