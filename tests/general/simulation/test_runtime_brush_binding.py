"""Simulator-neutral regression for the runtime PBD-to-rigid link binding."""

from dataclasses import dataclass

import pytest

from robot_cleaner.simulation.genesis.robot.cleaning.runtime import GenesisRuntimeBrush
from robot_cleaner.simulation.robot.brush import BrushParameters


@dataclass(frozen=True)
class _Link:
    name: str
    idx: int
    idx_local: int
    position: "_Vector"
    quaternion: "_Vector"

    def get_pos(self) -> "_Vector":
        return self.position

    def get_quat(self) -> "_Vector":
        return self.quaternion


@dataclass(frozen=True)
class _Robot:
    links: tuple[_Link, ...]

    def get_dofs_position(self) -> object:
        raise AssertionError("brush attachment must not read actuator positions")


@dataclass
class _Vector:
    values: list[float]

    def tolist(self) -> list[float]:
        return self.values


@dataclass
class _Positions:
    values: list[list[float]]

    def tolist(self) -> list[list[float]]:
        return self.values


class _Brush:
    n_particles = 4

    def __init__(self) -> None:
        self.fixed_link_index: int | None = None
        self.fixed_particle_indices: list[int] = []
        self.positions = [
            [0.0, -0.1, 0.0],
            [0.0, 0.1, 0.0],
            [1.0, -0.1, 0.0],
            [1.0, 0.1, 0.0],
        ]

    def get_particles_pos(self) -> _Positions:
        return _Positions(self.positions)

    def fix_particles_to_link(
        self, link_idx: int, particles_idx_local: list[int]
    ) -> None:
        self.fixed_link_index = link_idx
        self.fixed_particle_indices = particles_idx_local


def test_runtime_brush_uses_global_link_index_after_static_scene_entities() -> None:
    brush = _Brush()
    head = _Link(
        "cleaning_head",
        idx=42,
        idx_local=7,
        position=_Vector([0.0, 0.0, 0.0]),
        quaternion=_Vector([1.0, 0.0, 0.0, 0.0]),
    )
    robot = _Robot(links=(head,))

    runtime_brush = GenesisRuntimeBrush(brush, robot, BrushParameters())

    assert runtime_brush.particle_count == 4
    assert brush.fixed_link_index == 42
    assert brush.fixed_link_index != 7
    assert brush.fixed_particle_indices == [0, 1]


def test_runtime_brush_compression_is_invariant_to_rigid_head_translation() -> None:
    brush = _Brush()
    head = _Link(
        "cleaning_head",
        idx=42,
        idx_local=7,
        position=_Vector([0.0, 0.0, 0.0]),
        quaternion=_Vector([1.0, 0.0, 0.0, 0.0]),
    )
    runtime_brush = GenesisRuntimeBrush(brush, _Robot(links=(head,)), BrushParameters())
    runtime_brush.record_rest_depth()

    translation = (0.5, 0.2, 0.3)
    head.position.values[:] = translation
    for particle in brush.positions:
        for index, offset in enumerate(translation):
            particle[index] += offset

    assert runtime_brush.compression_m() == 0.0

    head.quaternion.values[:] = [2**-0.5, 0.0, 0.0, 2**-0.5]
    for particle in brush.positions:
        local_x = particle[0] - translation[0]
        local_y = particle[1] - translation[1]
        particle[0] = translation[0] - local_y
        particle[1] = translation[1] + local_x

    assert runtime_brush.compression_m() == 0.0

    brush.positions[2][1] -= 0.01
    brush.positions[3][1] -= 0.01
    assert runtime_brush.compression_m() == pytest.approx(0.01)
