"""Fixed-shape floating arrays for the contracts that are computed on.

A tuple of three floats is a convenient literal and a poor operand. Every step
of arithmetic builds a new tuple, and the batched planning work already paid for
that once: the working-position search fell from `49.2 s` to `0.35 s` when the
frame transforms became array operations. A data model that a planner or a
controller computes on carries a `numpy` array here.

These contracts are frozen but their arrays are not: constructing one from a
tuple copies once, constructing one from an array keeps the caller's buffer, and
a published array must not be mutated in place.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import numpy as np
from pydantic import BeforeValidator


def _fixed_shape(shape: tuple[int, ...], name: str) -> Callable[[object], np.ndarray]:
    def validate(value: object) -> np.ndarray:
        array = np.asarray(value, dtype=float)
        if array.shape != shape:
            expected = "x".join(str(extent) for extent in shape)
            raise ValueError(f"{name}_SHAPE_MUST_BE_{expected}")
        if not np.all(np.isfinite(array)):
            raise ValueError(f"{name}_MUST_BE_FINITE")
        return array

    return validate


FloatArray3 = Annotated[
    np.ndarray, BeforeValidator(_fixed_shape((3,), "FLOAT_ARRAY_3"))
]
FloatArray4 = Annotated[
    np.ndarray, BeforeValidator(_fixed_shape((4,), "FLOAT_ARRAY_4"))
]
FloatArray3x2 = Annotated[
    np.ndarray, BeforeValidator(_fixed_shape((3, 2), "FLOAT_ARRAY_3X2"))
]
