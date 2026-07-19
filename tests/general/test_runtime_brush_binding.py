"""Simulator-neutral regression for the runtime PBD-to-rigid link binding."""

from dataclasses import dataclass

from robot_cleaner.simulation.brush import BrushParameters
from robot_cleaner.simulation.genesis.robot.cleaning.runtime import GenesisRuntimeBrush


@dataclass(frozen=True)
class _Link:
    name: str
    idx: int
    idx_local: int


@dataclass(frozen=True)
class _Robot:
    links: tuple[_Link, ...]

    def get_dofs_position(self) -> object:
        raise AssertionError("brush attachment must not read actuator positions")


class _Positions:
    def tolist(self) -> list[list[float]]:
        return [
            [0.0, -0.1, 0.0],
            [0.0, 0.1, 0.0],
            [1.0, -0.1, 0.0],
            [1.0, 0.1, 0.0],
        ]


class _Brush:
    n_particles = 4

    def __init__(self) -> None:
        self.fixed_link_index: int | None = None
        self.fixed_particle_indices: list[int] = []

    def get_particles_pos(self) -> _Positions:
        return _Positions()

    def fix_particles_to_link(
        self, link_idx: int, particles_idx_local: list[int]
    ) -> None:
        self.fixed_link_index = link_idx
        self.fixed_particle_indices = particles_idx_local


def test_runtime_brush_uses_global_link_index_after_static_scene_entities() -> None:
    brush = _Brush()
    robot = _Robot(links=(_Link("cleaning_head", idx=42, idx_local=7),))

    runtime_brush = GenesisRuntimeBrush(brush, robot, BrushParameters())

    assert runtime_brush.particle_count == 4
    assert brush.fixed_link_index == 42
    assert brush.fixed_link_index != 7
    assert brush.fixed_particle_indices == [0, 1]
