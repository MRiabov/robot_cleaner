"""Validated conversion helpers at the Genesis tensor boundary."""

from collections.abc import Sequence
from typing import cast

from robot_cleaner.simulation.genesis.runtime.protocols import _ArrayLike, _TensorLike


def float_list(value: _TensorLike) -> list[float]:
    raw = value.detach().cpu().tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis tensor did not produce a list")
    return [_as_float(item) for item in cast(list[object], raw)]


def float_matrix(value: _TensorLike | _ArrayLike) -> list[list[float]]:
    raw = value.tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis array did not produce a matrix")
    matrix: list[list[float]] = []
    for row in cast(list[object], raw):
        if not isinstance(row, list):
            raise TypeError("Genesis array row is not a list")
        matrix.append([_as_float(item) for item in cast(list[object], row)])
    return matrix


def has_contact(force: Sequence[float]) -> bool:
    return sum(component * component for component in force) > 1.0e-8


def _as_float(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError("Genesis numeric output contains a non-number")
    return float(value)
