"""Where the mast's bodies are at a mast pose.

The mast is one outer boom, the telescopes that slide out of it, the rigid head,
and the bristle bed. Two readers need those bodies over a layer of poses: the
mast path planner searches them, and the mast guardrail clamps them. So the
shape lives beside the kinematics rather than inside either reader.

The boom is a capsule in the guardrail's language; a box that circumscribes it
is conservative for a keep-out test. It can refuse a pose the capsule would
clear, by at most `(sqrt(2) - 1) * radius` at a corner, and it never admits one
the capsule would not. A conservative refusal is the direction a safety bound
may err in; an optimistic admission is not.

The head and tip boxes are built from the brush parameters, so the bed's
envelope has one definition: the tips span the carrier arc at the tip radius,
and the rigid carrier sits behind them at the root radius.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import cos, isfinite, radians, sin
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import ArrayLike, NDArray

from robot_cleaner.simulation.hardware_definition.brush import (
    BED_HALF_LENGTH_M,
    BrushParameters,
)

if TYPE_CHECKING:
    from robot_cleaner.simulation.hardware_definition.kinematics import (
        MastKinematics,
    )

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

# The P0 boom and telescope cross-sections measured from `p0_robot.urdf`: the outer
# tube is `0.105 m` square with `0.13 m` collars, and the widest exposed section
# is `0.085 m` square with `0.10 m` collars. The cross-section is the collar's,
# so a collar cannot pass closer than the tube it sits on.
BOOM_LENGTH_M = 1.5
BOOM_HALF_WIDTH_M = 0.065
EXTENSION_HALF_WIDTH_M = 0.050
# A loaded mast bends, so the measured head can sit short of the nominal boom
# end. A shortfall past this is a calibration that no longer describes the
# mechanism, not a deflection, and the geometry refuses it.
MAXIMUM_BOOM_SHORTFALL_M = 0.05


class MastBodyClass(StrEnum):
    """Which part of the mast a body stands for."""

    BOOM = "BOOM"
    EXTENSION = "EXTENSION"
    HEAD = "HEAD"
    TIPS = "TIPS"


@dataclass(frozen=True, slots=True)
class MastBodyGeometry:
    """The measured cross-sections and head offsets of one mast.

    Offsets are components in the body frame of the boom: lateral across the
    bed, side along the brush face's normal, and boom along the mast.
    """

    boom_length_m: float
    boom_half_width_m: float
    extension_half_width_m: float
    head_offset_m: FloatArray
    head_half_extents_m: FloatArray
    tip_offset_m: FloatArray
    tip_half_extents_m: FloatArray

    def __post_init__(self) -> None:
        positive = (
            self.boom_length_m,
            self.boom_half_width_m,
            self.extension_half_width_m,
        )
        if any(not isfinite(value) or value <= 0.0 for value in positive):
            raise ValueError("MAST_BODY_GEOMETRY_HAS_NO_EXTENT")
        for offset, extents in (
            (self.head_offset_m, self.head_half_extents_m),
            (self.tip_offset_m, self.tip_half_extents_m),
        ):
            if offset.shape != (3,) or extents.shape != (3,):
                raise ValueError("MAST_BODY_GEOMETRY_OFFSET_MUST_BE_A_VECTOR")
            if not np.all(np.isfinite(offset)) or np.any(extents <= 0.0):
                raise ValueError("MAST_BODY_GEOMETRY_OFFSET_NOT_USABLE")


def mast_body_geometry(
    parameters: BrushParameters = BrushParameters(),
    *,
    boom_length_m: float = BOOM_LENGTH_M,
    boom_half_width_m: float = BOOM_HALF_WIDTH_M,
    extension_half_width_m: float = EXTENSION_HALF_WIDTH_M,
) -> MastBodyGeometry:
    """Return one mast's body geometry from its brush and boom dimensions.

    The head and tip boxes are expressed from the head's own origin, which is
    where the boom axis meets the head. The bed's tips lie on an arc of
    `tip_radius_m` about an axis `standoff - tip_radius` behind the head face,
    so the tip envelope's forward face lands on `brush_face_standoff_m`.
    """
    axis_to_face = parameters.brush_face_standoff_m - parameters.tip_radius_m
    half_arc = radians(parameters.carrier_arc_deg) / 2.0
    # The tip envelope is the tip arc, not the root-to-tip sector: the tips sit
    # on `tip_radius_m`, so the arc's near and far faces are both tip-radius
    # coordinates. A box built from the carrier root would be several centimetres
    # taller than the bed and would refuse a lane the bed clears.
    tip_face_low = parameters.tip_radius_m * cos(half_arc)
    tip_face_high = parameters.tip_radius_m
    # The end-face tufts stand on the end faces and lean outward by the fan, so
    # their tips sit past the last curved-face column by the fan's lateral
    # component.
    tip_half_length = BED_HALF_LENGTH_M
    if parameters.end_face_tufts:
        tip_half_length += parameters.bristle_length_m * sin(
            radians(parameters.end_face_tuft_fan_deg)
        )
    return MastBodyGeometry(
        boom_length_m=boom_length_m,
        boom_half_width_m=boom_half_width_m,
        extension_half_width_m=extension_half_width_m,
        head_offset_m=np.array([0.0, axis_to_face, 0.0]),
        head_half_extents_m=np.array(
            [
                BED_HALF_LENGTH_M,
                parameters.root_radius_m,
                parameters.root_radius_m,
            ]
        ),
        tip_offset_m=np.array(
            [0.0, axis_to_face + 0.5 * (tip_face_low + tip_face_high), 0.0]
        ),
        tip_half_extents_m=np.array(
            [
                tip_half_length,
                0.5 * (tip_face_high - tip_face_low),
                parameters.tip_radius_m * sin(half_arc),
            ]
        ),
    )


P0_MAST_BODY_GEOMETRY = mast_body_geometry()


@dataclass(frozen=True, slots=True)
class MastBodyPoses:
    """The mast's bodies at a layer of poses: `(poses, bodies, ...)`."""

    centers_m: FloatArray
    rotations: FloatArray
    half_extents_m: FloatArray
    classes: tuple[MastBodyClass, ...]

    @property
    def tips(self) -> BoolArray:
        """Return which bodies are the brush's bristle tips."""
        return np.array(
            [body_class is MastBodyClass.TIPS for body_class in self.classes],
            dtype=bool,
        )


def boom_axis(rotation: FloatArray, yaw: ArrayLike, elevation: ArrayLike) -> FloatArray:
    """Return the unit vector the boom points along, broadcast over the pose."""
    yaw, elevation = np.broadcast_arrays(
        np.asarray(yaw, dtype=float), np.asarray(elevation, dtype=float)
    )
    local = np.stack(
        [
            np.sin(elevation) * np.cos(yaw),
            np.sin(elevation) * np.sin(yaw),
            np.cos(elevation),
        ],
        axis=-1,
    )
    return local @ np.asarray(rotation, dtype=float).T


def boom_side(rotation: FloatArray, yaw: ArrayLike, elevation: ArrayLike) -> FloatArray:
    """Return the unit vector the brush face looks along, broadcast over the pose."""
    yaw, elevation = np.broadcast_arrays(
        np.asarray(yaw, dtype=float), np.asarray(elevation, dtype=float)
    )
    local = np.stack(
        [
            np.cos(elevation) * np.cos(yaw),
            np.cos(elevation) * np.sin(yaw),
            -np.sin(elevation),
        ],
        axis=-1,
    )
    return local @ np.asarray(rotation, dtype=float).T


def mast_bodies(kinematics: "MastKinematics", poses: FloatArray) -> MastBodyPoses:
    """Return the boom, the extension, the head, and the tips at each pose.

    `poses` is `(N, 3)` in yaw, elevation, extension order, or a single `(3,)`
    pose. The boom runs from the pivot to the boom top; the extension runs from
    there to the head's origin; the head and the tip envelope stand off the boom
    along the brush face's normal.

    The boxes follow the same rigid joint description as `brush_point`: the
    measured reference pose carries the bend the joints cannot report, and a
    mast that bends away from the description is the mast guardrail's
    measured-contact matter, not a second geometry here.
    """
    geometry = kinematics.bodies
    array = np.asarray(poses, dtype=float).reshape(-1, 3)
    yaw, elevation, extension = (array[:, index] for index in range(3))
    axis = boom_axis(kinematics.chassis_rotation, yaw, elevation)
    side = boom_side(kinematics.chassis_rotation, yaw, elevation)
    lateral = np.cross(side, axis)
    pivot = kinematics.pivot_at(yaw)
    along = kinematics.along_offset_m + extension - kinematics.reference_extension_m
    if bool(np.any(along < geometry.boom_length_m - MAXIMUM_BOOM_SHORTFALL_M)):
        raise ValueError("MAST_BODY_EXTENSION_SHORTENS_THE_BOOM")
    attach = pivot + along[:, None] * axis
    extension_end = np.maximum(along, geometry.boom_length_m)
    extension_half_length = 0.5 * (extension_end - geometry.boom_length_m)
    poses_count = array.shape[0]

    centers = np.stack(
        [
            pivot + 0.5 * geometry.boom_length_m * axis,
            pivot + 0.5 * (geometry.boom_length_m + extension_end)[:, None] * axis,
            attach + _place(geometry.head_offset_m, lateral, side, axis),
            attach + _place(geometry.tip_offset_m, lateral, side, axis),
        ],
        axis=1,
    )
    half_widths = np.stack(
        [
            np.full((poses_count, 3), geometry.boom_half_width_m),
            np.full((poses_count, 3), geometry.extension_half_width_m),
            np.broadcast_to(geometry.head_half_extents_m, (poses_count, 3)),
            np.broadcast_to(geometry.tip_half_extents_m, (poses_count, 3)),
        ],
        axis=1,
    )
    half_widths[:, 0, 2] = 0.5 * geometry.boom_length_m
    half_widths[:, 1, 2] = extension_half_length
    body_rotation = np.stack([lateral, side, axis], axis=-1)
    rotations = np.broadcast_to(
        body_rotation[:, None, :, :], (poses_count, 4, 3, 3)
    ).copy()
    return MastBodyPoses(
        centers_m=centers,
        rotations=rotations,
        half_extents_m=half_widths,
        classes=(
            MastBodyClass.BOOM,
            MastBodyClass.EXTENSION,
            MastBodyClass.HEAD,
            MastBodyClass.TIPS,
        ),
    )


def _place(
    offset: FloatArray, lateral: FloatArray, side: FloatArray, axis: FloatArray
) -> FloatArray:
    """Return an offset given in the body frame as world-frame points."""
    return offset[0] * lateral + offset[1] * side + offset[2] * axis
