"""The built mechanism carries the mass the component list declares."""

from __future__ import annotations

import numpy as np
import pytest

from robot_cleaner.simulation.hardware_definition.mass_components import (
    CHASSIS_BODY,
    TANK_WATER_BODY,
    load_mass_components,
)
from robot_cleaner.simulation.mujoco.robot import build_robot_spec

# One build per run: the four checks below read the same compiled mechanism.
MECHANISM = build_robot_spec().spec.compile()


def test_the_declared_base_mass_is_the_sum_of_the_components() -> None:
    """A mistyped component shows up as a sum that no longer agrees."""
    mass = load_mass_components()

    assert mass.base_mass_kg == mass.declared_base_mass_kg
    assert sum(component.mass_kg for component in mass.components) == (
        mass.declared_base_mass_kg
    )


def test_the_built_base_mass_matches_the_component_list() -> None:
    """The wheels, legs, pads, and chassis bodies of the build add up."""
    mass = load_mass_components()

    total_kg = float(np.sum(MECHANISM.body_mass))
    mast_kg = float(MECHANISM.body_subtreemass[MECHANISM.body("mast_yaw_base").id])
    water_kg = float(MECHANISM.body_mass[MECHANISM.body(TANK_WATER_BODY).id])

    assert total_kg - mast_kg == pytest.approx(mass.base_mass_kg + water_kg, abs=1.0e-6)
    assert water_kg == pytest.approx(mass.tank_capacity_kg, abs=1.0e-6)


def test_the_chassis_rigid_masses_sit_where_the_components_put_them() -> None:
    """Each chassis-rigid component is one mass body at its declared centre."""
    mass = load_mass_components()

    for component in mass.chassis_components:
        body_id = MECHANISM.body(component.id).id
        assert MECHANISM.body_mass[body_id] == pytest.approx(component.mass_kg)
        assert np.all(MECHANISM.body_ipos[body_id] == 0.0)
        assert np.all(MECHANISM.body_pos[body_id] == component.center_m)
    assert MECHANISM.body(CHASSIS_BODY).id == MECHANISM.body("chassis").id


def test_the_chassis_frame_sits_at_the_declared_height() -> None:
    """The gate's ground offset is the wheel's own radius and axle height."""
    mass = load_mass_components()

    wheel_id = MECHANISM.body("wheel_rear_left").id
    tread_radius_m = next(
        float(MECHANISM.geom_size[geom_id][0])
        for geom_id in range(MECHANISM.ngeom)
        if MECHANISM.geom_bodyid[geom_id] == wheel_id
        and MECHANISM.geom_type[geom_id] == 4  # mjGEOM_ELLIPSOID, the rounded tread
    )

    assert -float(MECHANISM.body_pos[wheel_id][2]) + tread_radius_m == pytest.approx(
        mass.chassis_height_m
    )
