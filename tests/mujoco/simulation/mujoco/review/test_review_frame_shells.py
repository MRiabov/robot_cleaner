"""A rendered frame draws one geometry per part, and it is the one that collides.

The URDF import makes a geom from each `<visual>` element and one from each
`<collision>` element. The renderer draws both groups, so a part whose two geoms
coincide was drawn twice: the same box in two colours, with the depth test
choosing per pixel. These checks refuse that frame.
"""

from __future__ import annotations

import numpy as np

from robot_cleaner.simulation.mujoco.models import RobotBuildOptions
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.mujoco.robot import (
    HIDDEN_GEOM_GROUP,
    build_robot_spec,
)

# Rigid parts that carry a contact shape, so the drawn geometry is the one that
# collides.
RIGID_PARTS = (
    "mast_boom",
    "mast_extension_stage",
    "mast_extension_section_2",
    "mast_extension_section_3",
    "mast_extension_section_4",
    "cleaning_head",
    "front_chassis_camera",
    "rear_chassis_camera",
    "elevated_camera",
    "cleaning_head_camera",
)
CORNER_SIGNS = np.array(
    [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=float
)
TOLERANCE_M = 1.0e-6


class Mechanism:
    """A compiled robot and the poses the checks read."""

    def __init__(self) -> None:
        mujoco = native_mujoco()
        self.model = build_robot_spec(RobotBuildOptions()).spec.compile()
        self.data = mujoco.MjData(self.model)
        mujoco.mj_forward(self.model, self.data)

    def drawn(self) -> list[int]:
        return [
            geom
            for geom in range(self.model.ngeom)
            if self.model.geom_group[geom] < HIDDEN_GEOM_GROUP
        ]

    def shape_key(self, geom: int) -> tuple[object, ...]:
        return (
            int(self.model.geom_type[geom]),
            tuple(np.round(self.model.geom_size[geom], 6)),
            tuple(np.round(self.model.geom_pos[geom], 6)),
            tuple(np.round(self.model.geom_quat[geom], 6)),
        )

    def bounds(self, geom: int) -> tuple[np.ndarray, np.ndarray]:
        """The geom's world axis-aligned bounds at the rest pose."""
        half = self.model.geom_aabb[geom][3:6]
        rotation = self.data.geom_xmat[geom].reshape(3, 3)
        corners = (rotation @ (CORNER_SIGNS * half).T).T + self.data.geom_xpos[geom]
        return corners.min(axis=0), corners.max(axis=0)


def test_no_part_draws_two_coincident_geoms() -> None:
    """A part is drawn once; two faces at one pose fight for the depth test."""
    mechanism = Mechanism()
    for body in range(mechanism.model.nbody):
        seen: dict[tuple[object, ...], int] = {}
        for geom in mechanism.drawn():
            if mechanism.model.geom_bodyid[geom] != body:
                continue
            key = mechanism.shape_key(geom)
            assert key not in seen, (
                f"{mechanism.model.body(body).name} draws two geoms at the same "
                f"pose: {seen[key]} and {geom}"
            )
            seen[key] = geom


def test_a_rigid_part_draws_the_geom_it_collides_with() -> None:
    """The mast, the head, and the camera are drawn as the shape that collides."""
    mechanism = Mechanism()
    for name in RIGID_PARTS:
        body = mechanism.model.body(name).id
        drawn_colliders = [
            geom
            for geom in mechanism.drawn()
            if mechanism.model.geom_bodyid[geom] == body
            and mechanism.model.geom_contype[geom] != 0
        ]
        assert drawn_colliders, f"{name} draws no geometry that collides"


def test_the_cleaning_head_camera_rods_draw_the_geom_that_collides() -> None:
    """The rear boom is drawn where it collides, so a wall that stops it is real."""
    mechanism = Mechanism()
    mujoco = native_mujoco()
    body = mechanism.model.body("mast_extension_section_4").id
    rods = [
        geom
        for geom in mechanism.drawn()
        if mechanism.model.geom_bodyid[geom] == body
        and int(mechanism.model.geom_type[geom]) == mujoco.mjtGeom.mjGEOM_CYLINDER
    ]
    assert len(rods) == 2
    assert all(int(mechanism.model.geom_contype[geom]) != 0 for geom in rods)


def test_a_contact_only_geom_sits_inside_the_drawn_part() -> None:
    """A shape drawn for contact alone is hidden inside the part it stands for."""
    mechanism = Mechanism()
    for geom in range(mechanism.model.ngeom):
        if mechanism.model.geom_group[geom] != 0:
            continue
        body = mechanism.model.geom_bodyid[geom]
        low, high = mechanism.bounds(geom)
        covering = [
            other
            for other in mechanism.drawn()
            if mechanism.model.geom_bodyid[other] == body
            and mechanism.model.geom_group[other] != 0
            and _contains(mechanism.bounds(other), low, high)
        ]
        assert covering, (
            f"{mechanism.model.body(body).name} draws a contact shape that no "
            f"drawn geometry covers: {geom}"
        )


def test_a_solver_device_is_outside_every_drawn_group() -> None:
    """A tuft's contact sphere and the stop pair are contact, not product."""
    mechanism = Mechanism()
    devices = [
        geom
        for geom in range(mechanism.model.ngeom)
        if mechanism.model.geom_contype[geom] != 0
        and (
            mechanism.model.body(mechanism.model.geom_bodyid[geom]).name.startswith(
                "tuft_"
            )
            or mechanism.model.geom(geom).name
            in ("elevation_stop_block", "elevation_stop_sphere")
        )
    ]
    assert len(devices) == 42, (
        f"expected 40 tuft spheres and the stop pair, got {len(devices)}"
    )
    for geom in devices:
        assert mechanism.model.geom_group[geom] == HIDDEN_GEOM_GROUP, (
            f"{mechanism.model.geom(geom).name or geom} is a solver device and "
            "every frame draws it"
        )


def _contains(
    outer: tuple[np.ndarray, np.ndarray], low: np.ndarray, high: np.ndarray
) -> bool:
    outer_low, outer_high = outer
    return bool(
        np.all(low >= outer_low - TOLERANCE_M)
        and np.all(high <= outer_high + TOLERANCE_M)
    )
