"""The stroke a mast pose may use at each elevation.

Hardware ADR 08 permits less stroke as the mast comes down. The forward offset
of the mass grows with the cosine of the elevation above the ground while the
support line does not, so a pose that is stable at the top of the working
elevation band tips the machine at the bottom of it. The curve is evaluated on
the shipped feasibility parameter set, whose mass rows are the machine's one mass
list, so the curve and the gate describe one machine.

The joint's elevation is a forward tilt from vertical; the curve is measured
above the ground, so the conversion happens once here.
"""

from __future__ import annotations

from itertools import pairwise
from math import degrees
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
)


class MastStrokePoint(BaseModel):
    """One elevation above the ground and the stroke permitted there."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    tilt_deg: Annotated[float, Field(ge=0.0, le=90.0)]
    stroke_m: Annotated[float, Field(ge=0.0, le=5.0)]


class MastStrokeEnvelope(BaseModel):
    """A versioned stroke-versus-elevation limit for the telescopic mast."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: Annotated[str, Field(min_length=1)]
    points: Annotated[tuple[MastStrokePoint, ...], Field(min_length=2)]

    def allowed_stroke_m(self, elevation_rad: float) -> float:
        """Return the stroke permitted at a forward tilt from vertical."""
        tilt_deg = 90.0 - degrees(elevation_rad)
        first, last = self.points[0], self.points[-1]
        if tilt_deg < first.tilt_deg:
            return 0.0
        if tilt_deg >= last.tilt_deg:
            return last.stroke_m
        for lower, upper in pairwise(self.points):
            if tilt_deg <= upper.tilt_deg:
                span = upper.tilt_deg - lower.tilt_deg
                fraction = (tilt_deg - lower.tilt_deg) / span
                return lower.stroke_m + fraction * (upper.stroke_m - lower.stroke_m)
        return last.stroke_m

    def permits(self, yaw_rad: float, elevation_rad: float, extension_m: float) -> bool:
        """Return whether a pose is inside the joint travel and the stroke limit."""
        if (
            not MAST_YAW_MIN_RAD <= yaw_rad <= MAST_YAW_MAX_RAD
            or not MAST_ELEVATION_MIN_RAD <= elevation_rad <= MAST_ELEVATION_MAX_RAD
            or extension_m < MAST_EXTENSION_MIN_M - 1.0e-9
        ):
            return False
        return extension_m <= self.allowed_stroke_m(elevation_rad) + 1.0e-9


# The `0.15 m` clearance curve on the shipped feasibility set, with the `4.5 kg`
# sequential design mast at full tank. Full stroke from about 55 degrees above
# the ground; below that the permitted stroke falls with the forward offset.
# Regenerate from scripts/numeric-derivation/hardware/research/mast_reach_limits.
P0_MAST_STROKE_ENVELOPE = MastStrokeEnvelope(
    revision="p0-mast-stroke-v1",
    points=(
        MastStrokePoint(tilt_deg=30.0, stroke_m=3.92),
        MastStrokePoint(tilt_deg=35.0, stroke_m=4.07),
        MastStrokePoint(tilt_deg=40.0, stroke_m=4.28),
        MastStrokePoint(tilt_deg=45.0, stroke_m=4.54),
        MastStrokePoint(tilt_deg=50.0, stroke_m=4.88),
        MastStrokePoint(tilt_deg=55.0, stroke_m=5.00),
        MastStrokePoint(tilt_deg=60.0, stroke_m=5.00),
        MastStrokePoint(tilt_deg=65.0, stroke_m=5.00),
        MastStrokePoint(tilt_deg=70.0, stroke_m=5.00),
        MastStrokePoint(tilt_deg=75.0, stroke_m=5.00),
        MastStrokePoint(tilt_deg=80.0, stroke_m=5.00),
    ),
)
