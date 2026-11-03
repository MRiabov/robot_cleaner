"""The brush-pose channel's models and constants.

Backs ``docs/hardware/brush-pose.md``. The channel's job is to turn the mast's
deflection, the head's angle, and the camera's latency into numbers the contact
bound can spend. This file holds the recorded references and the assumed
constants; ``derive.py`` does the arithmetic.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# The mast as described in simulation hardware-definition: four telescopic
# sections, each 1.45 m long and 1.25 m of travel, leaving 0.20 m of overlap at
# full extension, on top of a boom whose trunnion is the lowest bending station.
MAST_SECTION_COUNT = 4
MAST_SECTION_LENGTH_M = 1.45
MAST_SECTION_STROKE_M = 1.25
MAST_SECTION_OVERLAP_M = 0.20
MAST_FULL_REACH_M = 6.5

# The recorded static reference: the stepped Euler-Bernoulli beam deflects the
# tip 0.1127 m at 6.5 m reach under a 5 N transverse load. The simulated mast
# measured 0.1256 m. This is a reference, not a measurement of a built mast.
DEFLECTION_REFERENCE_M = 0.1127
DEFLECTION_REFERENCE_LOAD_N = 5.0

# A 10 m/s wind on the full mast is about 68 N.m at the elevation joint, so the
# tip-equivalent transverse load is that moment over the reach.
WIND_REFERENCE_SPEED_M_S = 10.0
WIND_REFERENCE_JOINT_MOMENT_N_M = 68.0

# The cleaning decision's operating window below first contact, spent on the
# pane surface and the mast deflection together (cleaning ADR 06).
OPERATING_WINDOW_M = 0.018

# The reduced beam the simulator carries: five stations, two orthogonal axes,
# so ten passive coordinates.
ELASTIC_STATION_COUNT = 5

# The camera channel: a 1 MP sensor over a 60 degree field of view, a centroid
# good to a tenth of a pixel, and an end-to-end latency of 50 ms. These are
# design targets for the pose camera, not measured properties of one.
CAMERA_HORIZONTAL_PIXELS = 1000.0
CAMERA_HORIZONTAL_FOV_RAD = 1.0471975511965976
CAMERA_CENTROID_PIXEL_FRACTION = 0.1
CAMERA_LATENCY_S = 0.050
PHASE_MARGIN_RAD = 0.7853981633974483

# The wobble the preload is sized against (cleaning ADR 13), and the damping the
# simulation assumes against the damping a carbon tube usually has. The second
# is why the settling time is a bench measurement.
WOBBLE_FREQUENCY_HZ = 1.0
SIMULATED_DAMPING_RATIO = 0.70
CARBON_DAMPING_RATIO = 0.02
SETTLING_FRACTION = 0.05


class DeflectionBudget(BaseModel):
    """The pane-normal deflection against the window that must absorb it."""

    model_config = ConfigDict(frozen=True)

    reference_deflection_m: Annotated[float, Field(gt=0.0)]
    reference_load_n: Annotated[float, Field(gt=0.0)]
    effective_bending_stiffness_n_m2: Annotated[float, Field(gt=0.0)]
    operating_window_m: Annotated[float, Field(gt=0.0)]
    deflection_over_window: Annotated[float, Field(gt=0.0)]


class WindLimit(BaseModel):
    """The wind speed at which the deflection spends the whole window."""

    model_config = ConfigDict(frozen=True)

    tip_equivalent_load_at_reference_n: Annotated[float, Field(gt=0.0)]
    deflection_at_reference_m: Annotated[float, Field(gt=0.0)]
    load_at_window_n: Annotated[float, Field(gt=0.0)]
    speed_at_window_m_s: Annotated[float, Field(gt=0.0)]


class AngleSensitivity(BaseModel):
    """How much press depth one degree of head angle is worth."""

    model_config = ConfigDict(frozen=True)

    elevation_rad: Annotated[float, Field(ge=0.0)]
    gap_gradient_m_per_rad: float
    gap_gradient_mm_per_deg: float


class LatencyBound(BaseModel):
    """The loop a delayed camera may close, and the motion it misses."""

    model_config = ConfigDict(frozen=True)

    latency_s: Annotated[float, Field(gt=0.0)]
    crossover_hz: Annotated[float, Field(gt=0.0)]
    window_amplitude_motion_m: Annotated[float, Field(ge=0.0)]
    deflection_amplitude_motion_m: Annotated[float, Field(ge=0.0)]


class MarkerObservability(BaseModel):
    """Lateral constraints against the elastic degrees of freedom per axis."""

    model_config = ConfigDict(frozen=True)

    markers_per_section: Annotated[int, Field(ge=1)]
    marker_count: Annotated[int, Field(ge=1)]
    elastic_degrees_per_axis: Annotated[int, Field(ge=1)]
    redundancy: int


class MarkerResolution(BaseModel):
    """The lateral distance one centroid pixel represents at a range."""

    model_config = ConfigDict(frozen=True)

    range_m: Annotated[float, Field(gt=0.0)]
    pixel_angle_rad: Annotated[float, Field(gt=0.0)]
    metres_per_pixel_m: Annotated[float, Field(gt=0.0)]
    metres_per_centroid_m: Annotated[float, Field(gt=0.0)]


class SettlingTime(BaseModel):
    """How long a wobble at one damping ratio takes to fall to the fraction."""

    model_config = ConfigDict(frozen=True)

    damping_ratio: Annotated[float, Field(gt=0.0)]
    frequency_hz: Annotated[float, Field(gt=0.0)]
    settling_time_s: Annotated[float, Field(gt=0.0)]


class BrushPoseResults(BaseModel):
    """The values the brush-pose document cites."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    deflection: DeflectionBudget
    wind: WindLimit
    angle_sensitivity: tuple[AngleSensitivity, ...]
    latency: LatencyBound
    observability: tuple[MarkerObservability, ...]
    resolution: tuple[MarkerResolution, ...]
    settling: tuple[SettlingTime, ...]
