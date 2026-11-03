# ruff: noqa: ANN401
# The MuJoCo model and data handles are C objects with no Python stub,
# so the geometry helpers below take them as `Any`.
"""A telescoping section may tilt only as far as the tube below it allows.

The elastic stations sit at the foot of each telescoping section, so a station's
hinge is inside the tube that section slides out of. At the old fixed `0.20 rad`
limit the section leaned through the wall of the tube below: at a `0.10 rad` kink
its surface stood `73` to `108 mm` outside it, where the clearance is `7.5 mm`.
The limit now follows the overlap, which is what a real telescope does.
"""

from __future__ import annotations

from math import asin, degrees
from typing import Any

import numpy as np
import pytest

from robot_cleaner.simulation.mujoco.kinematics import (
    MAST_HINGE_LIMIT_FRACTION,
    limit_mast_hinges,
    resolve_mast_stations,
)
from robot_cleaner.simulation.mujoco.models import RobotBuildOptions
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import build_robot_spec

EXTENSIONS_M = (0.0, 0.5, 1.25, 1.79, 2.5, 5.0)
TUBE_M = 1.45


def _mechanism(total_extension_m: float) -> tuple[Any, Any, Any]:
    mujoco = native_mujoco()
    model = build_robot_spec(RobotBuildOptions()).spec.compile()
    data = mujoco.MjData(model)
    # The telescope spends the tip section first, so the per-section travel is a
    # prefix of the joint order.
    joint = 0
    remaining = total_extension_m
    for name in (
        "mast_extension",
        "mast_extension_section_2",
        "mast_extension_section_3",
        "mast_extension_section_4",
    ):
        share = min(max(remaining - (3 - joint) * 1.25, 0.0), 1.25)
        data.qpos[model.joint(name).qposadr[0]] = share
        joint += 1
    native_mujoco().mj_forward(model, data)
    stations = resolve_mast_stations(model)
    limit_mast_hinges(model, data, stations)
    return model, data, stations


def test_the_limit_is_the_clearance_angle_of_the_overlap() -> None:
    """At every extension the bound is asin(clearance / overlap), from the slide."""
    for total in EXTENSIONS_M:
        model, _data, stations = _mechanism(total)
        assert len(stations) == 4
        for station in stations:
            overlap = max(
                station.tube_length_m - float(_data.qpos[station.slide_qpos_address]),
                0.05,
            )
            expected = MAST_HINGE_LIMIT_FRACTION * asin(
                min(station.clearance_m / overlap, 1.0)
            )
            for joint_id in (station.yaw_joint_id, station.pitch_joint_id):
                low, high = model.jnt_range[joint_id]
                assert low == pytest.approx(-expected, abs=1.0e-9)
                assert high == pytest.approx(expected, abs=1.0e-9)


def test_a_stacked_section_is_stiffer_than_an_extended_one() -> None:
    """The bound grows with extension: stacked is nearly rigid."""
    stacked = _mechanism(0.0)[0]
    extended = _mechanism(5.0)[0]
    stacked_limit = min(
        abs(stacked.jnt_range[joint_id][1])
        for joint_id in range(int(stacked.njnt))
        if stacked.joint(joint_id).name.startswith("mast_elastic")
    )
    extended_limit = max(
        abs(extended.jnt_range[joint_id][1])
        for joint_id in range(int(extended.njnt))
        if extended.joint(joint_id).name.startswith("mast_elastic")
    )
    assert degrees(stacked_limit) < 0.5
    assert degrees(extended_limit) > 2.0


def test_no_section_leans_through_the_tube_below_it() -> None:
    """At the limit and at any extension, no surface point exits the tube below."""
    for total in EXTENSIONS_M:
        model, data, stations = _mechanism(total)
        for station, upper_name, lower_name in zip(
            stations,
            (
                "mast_extension_stage",
                "mast_extension_section_2",
                "mast_extension_section_3",
                "mast_extension_section_4",
            ),
            (
                "mast_boom",
                "mast_extension_stage",
                "mast_extension_section_2",
                "mast_extension_section_3",
            ),
            strict=True,
        ):
            _, high = model.jnt_range[station.yaw_joint_id]
            for joint_id in (station.yaw_joint_id, station.pitch_joint_id):
                data.qpos[model.jnt_qposadr[joint_id]] = high
            native_mujoco().mj_kinematics(model, data)
            outside = _worst_outside(model, data, upper_name, lower_name)
            assert outside < 1.0e-6, (
                f"{upper_name} leaves the tube below by {outside * 1000.0:.1f} mm "
                f"at {total:.2f} m extension"
            )
            for joint_id in (station.yaw_joint_id, station.pitch_joint_id):
                data.qpos[model.jnt_qposadr[joint_id]] = 0.0
            native_mujoco().mj_kinematics(model, data)


def test_the_old_fixed_limit_is_the_failure_case() -> None:
    """A `0.20 rad` kink does leave the tube, so the check above can fail."""
    model, data, stations = _mechanism(1.79)
    for joint_id in (stations[3].yaw_joint_id, stations[3].pitch_joint_id):
        data.qpos[model.jnt_qposadr[joint_id]] = 0.20
    native_mujoco().mj_kinematics(model, data)
    outside = _worst_outside(
        model, data, "mast_extension_section_4", "mast_extension_section_3"
    )
    assert outside > 0.010, f"only {outside * 1000.0:.1f} mm outside"


def _worst_outside(model: Any, data: Any, upper_name: str, lower_name: str) -> float:
    """How far the upper tube's surface sits outside the lower tube's box."""
    upper = int(model.body(upper_name).id)
    lower = int(model.body(lower_name).id)
    upper_geom = _tube(model, upper)
    lower_geom = _tube(model, lower)
    upper_half = float(model.geom_size[upper_geom][0])
    lower_half = float(model.geom_size[lower_geom][0])
    upper_centre, upper_half_length = _tube_span(model, upper_geom)
    lower_centre, lower_half_length = _tube_span(model, lower_geom)
    rotation_upper = data.xmat[upper].reshape(3, 3)
    rotation_lower = data.xmat[lower].reshape(3, 3)
    worst = 0.0
    for z in np.linspace(
        upper_centre - upper_half_length, upper_centre + upper_half_length, 80
    ):
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            point = data.xpos[upper] + rotation_upper @ np.array(
                [sx * upper_half, sy * upper_half, z]
            )
            local = rotation_lower.T @ (point - data.xpos[lower])
            if not (
                lower_centre - lower_half_length
                <= local[2]
                <= lower_centre + lower_half_length
            ):
                continue
            outside = max(abs(local[0]) - lower_half, abs(local[1]) - lower_half, 0.0)
            worst = max(worst, float(outside))
    return worst


def _tube_span(model: Any, geom: int) -> tuple[float, float]:
    """The tube's centre and half length along its own axis."""
    return float(model.geom_pos[geom][2]), float(model.geom_size[geom][2])


def _tube(model: Any, body: int) -> int:
    return max(
        (
            index
            for index in range(int(model.ngeom))
            if int(model.geom_bodyid[index]) == body
        ),
        key=lambda index: float(model.geom_size[index][2]),
    )
