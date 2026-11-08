"""The keep-out volumes and limits the mast guardrail and its planner share.

One map-derived set, two readers: the mast guardrail clamps an applied step
against these volumes, and the mast path planner searches the same volumes
before it returns a route. A clearance lives on the volume it belongs to, so
neither reader can hold a second copy of the numbers.

Vectors and quaternions are fixed-shape `numpy` arrays, not tuples, because both
readers compute on them every tick and every search step.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.arrays import FloatArray3, FloatArray4


class MastGuardrailVolumeClass(StrEnum):
    """The class of a scene object, which decides its clearance and its report."""

    GENERAL_WALL = "GENERAL_WALL"
    WINDOW_RETURN = "WINDOW_RETURN"
    SILL = "SILL"
    LINTEL = "LINTEL"
    SCENE_OBJECT = "SCENE_OBJECT"
    TARGET = "TARGET"


class MastGuardrailKeepOutSource(StrEnum):
    """Where a keep-out volume set came from."""

    SCENE = "SCENE"
    ESTIMATED_MAP = "ESTIMATED_MAP"


class MastGuardrailKeepOutVolume(BaseModel):
    """One conservative box standing for one scene object the mast may not enter."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, arbitrary_types_allowed=True
    )

    scene_object_id: Annotated[str, Field(min_length=1, max_length=128)]
    volume_class: MastGuardrailVolumeClass
    center_m: FloatArray3
    orientation_wxyz: FloatArray4
    half_extents_m: FloatArray3
    clearance_m: Annotated[float, Field(ge=0.0)]
    tips_exempt: bool = False

    @model_validator(mode="after")
    def require_a_usable_box(self) -> "MastGuardrailKeepOutVolume":
        if np.any(self.half_extents_m <= 0.0):
            raise ValueError("MAST_GUARDRAIL_VOLUME_HAS_NO_EXTENT")
        if abs(float(self.orientation_wxyz @ self.orientation_wxyz) - 1.0) > 1.0e-3:
            raise ValueError("MAST_GUARDRAIL_VOLUME_ORIENTATION_NOT_UNIT")
        return self


class MastGuardrailKeepOutVolumeSet(BaseModel):
    """The precomputed set both the clamp and the planner read each tick."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, arbitrary_types_allowed=True
    )

    volumes: tuple[MastGuardrailKeepOutVolume, ...] = ()
    target_pane_id: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    target_frame_ids: tuple[str, ...] = ()
    source: MastGuardrailKeepOutSource
    observed_at_s: Annotated[float, Field(ge=0.0)]
    highest_window_top_m: float | None = None

    @model_validator(mode="after")
    def require_a_pane_for_target_frames(self) -> "MastGuardrailKeepOutVolumeSet":
        if self.target_frame_ids and self.target_pane_id is None:
            raise ValueError("MAST_GUARDRAIL_FRAME_WITHOUT_PANE")
        return self

    def as_arrays(self) -> MastGuardrailVolumeArrays:
        """Return the volumes as arrays; call it when the set is built, not per tick."""
        if not self.volumes:
            return MastGuardrailVolumeArrays(
                centers_m=np.zeros((0, 3), dtype=float),
                orientations_wxyz=np.zeros((0, 4), dtype=float),
                half_extents_m=np.zeros((0, 3), dtype=float),
                clearances_m=np.zeros((0,), dtype=float),
                tips_exempt=np.zeros((0,), dtype=bool),
            )
        return MastGuardrailVolumeArrays(
            centers_m=np.stack([volume.center_m for volume in self.volumes]),
            orientations_wxyz=np.stack(
                [volume.orientation_wxyz for volume in self.volumes]
            ),
            half_extents_m=np.stack([volume.half_extents_m for volume in self.volumes]),
            clearances_m=np.array(
                [volume.clearance_m for volume in self.volumes], dtype=float
            ),
            tips_exempt=np.array(
                [volume.tips_exempt for volume in self.volumes], dtype=bool
            ),
        )


@dataclass(frozen=True, slots=True)
class MastGuardrailVolumeArrays:
    """The volumes as contiguous arrays, converted once when the set is built.

    The search and the per-tick clamp both read this form; converting per pose
    would put a Python loop inside the work the arrays exist to remove
    (general-architecture ADR 09).
    """

    centers_m: np.ndarray
    orientations_wxyz: np.ndarray
    half_extents_m: np.ndarray
    clearances_m: np.ndarray
    tips_exempt: np.ndarray

    @property
    def count(self) -> int:
        return int(self.centers_m.shape[0])


class MastGuardrailParameters(BaseModel):
    """The mechanism values; this type is the published shape, not a second copy."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    soft_press_n: Annotated[float, Field(gt=0.0)]
    hard_press_n: Annotated[float, Field(gt=0.0)]
    soft_compression_m: Annotated[float, Field(gt=0.0)]
    hard_compression_m: Annotated[float, Field(gt=0.0)]
    general_wall_clearance_m: Annotated[float, Field(ge=0.0)]
    window_return_clearance_m: Annotated[float, Field(ge=0.0)]
    boom_clearance_m: Annotated[float, Field(ge=0.0)]
    press_hysteresis_n: Annotated[float, Field(ge=0.0)]
    compression_hysteresis_m: Annotated[float, Field(ge=0.0)]
    maximum_channel_age_s: Annotated[float, Field(gt=0.0)]
    height_ceiling_margin_m: Annotated[float, Field(ge=0.0)]

    @model_validator(mode="after")
    def require_an_ordered_pair(self) -> "MastGuardrailParameters":
        if self.hard_press_n <= self.soft_press_n:
            raise ValueError("MAST_GUARDRAIL_HARD_PRESS_NOT_ABOVE_SOFT")
        if self.hard_compression_m <= self.soft_compression_m:
            raise ValueError("MAST_GUARDRAIL_HARD_COMPRESSION_NOT_ABOVE_SOFT")
        if self.press_hysteresis_n >= self.soft_press_n:
            raise ValueError("MAST_GUARDRAIL_PRESS_HYSTERESIS_TOO_LARGE")
        if self.compression_hysteresis_m >= self.soft_compression_m:
            raise ValueError("MAST_GUARDRAIL_COMPRESSION_HYSTERESIS_TOO_LARGE")
        return self


# The versioned P0 values from the mechanism data models. The values are
# documented in `docs/simulation/hardware-definition/data-models.md`; this is
# their one code home until the P2 press measurement replaces the provisional
# pair. The target's carrier clearance is `BrushParameters`, not a second number.
P0_MAST_GUARDRAIL_PARAMETERS = MastGuardrailParameters(
    soft_press_n=10.0,
    hard_press_n=20.0,
    soft_compression_m=0.006,
    hard_compression_m=0.012,
    general_wall_clearance_m=0.10,
    window_return_clearance_m=0.010,
    boom_clearance_m=0.06,
    press_hysteresis_n=2.0,
    compression_hysteresis_m=0.001,
    maximum_channel_age_s=0.05,
    height_ceiling_margin_m=0.30,
)
