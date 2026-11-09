"""Turn the mast's deflection, angle, and latency into the contact bound.

Backs ``docs/hardware/brush-pose.md``. The question is what the pose channel has
to measure for the cleaning decision's ``18 mm`` operating window to close, and
which terms are large enough to matter.

Every value is arithmetic over a recorded reference or a stated constant in
``models.py``. Nothing here measures a built mast; the deflection reference is
the stepped Euler-Bernoulli beam the simulation is checked against, and the
carbon damping ratio is a material-typical figure that the bench has to replace.

    uv run --locked python scripts/numeric-derivation/hardware/brush_pose/derive.py
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import date
from pathlib import Path

NUMERIC_DERIVATION_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(NUMERIC_DERIVATION_ROOT))

from hardware.brush_pose.marker_geometry import marker_geometry  # noqa: E402
from hardware.brush_pose.models import (  # noqa: E402
    CAMERA_CENTROID_PIXEL_FRACTION,
    CAMERA_HORIZONTAL_FOV_RAD,
    CAMERA_HORIZONTAL_PIXELS,
    CAMERA_LATENCY_S,
    CARBON_DAMPING_RATIO,
    DEFLECTION_REFERENCE_LOAD_N,
    DEFLECTION_REFERENCE_M,
    ELASTIC_STATION_COUNT,
    MAST_FULL_REACH_M,
    MAST_SECTION_COUNT,
    OPERATING_WINDOW_M,
    PHASE_MARGIN_RAD,
    SETTLING_FRACTION,
    SIMULATED_DAMPING_RATIO,
    WIND_REFERENCE_JOINT_MOMENT_N_M,
    WIND_REFERENCE_SPEED_M_S,
    WOBBLE_FREQUENCY_HZ,
    AngleSensitivity,
    BrushPoseResults,
    DeflectionBudget,
    LatencyBound,
    MarkerObservability,
    MarkerResolution,
    SettlingTime,
    WindLimit,
)
from robot_cleaner.simulation.hardware_definition.brush import (  # noqa: E402
    BrushParameters,
)

# The elevations the sensitivity is quoted at: the 30 and 80 degree limits of
# the working range, the seed-801 presentation range, and the 45 degree midpoint.
SENSITIVITY_ELEVATIONS_RAD = (
    math.radians(30.0),
    math.radians(45.0),
    math.radians(58.0),
    math.radians(80.0),
)

# The ranges the marker resolution is quoted at: the mean and the far end of a
# mast seen from the base.
RESOLUTION_RANGES_M = (3.0, 6.5)


def effective_bending_stiffness_n_m2() -> float:
    """Return the stiffness implied by the recorded tip deflection reference."""
    return (
        DEFLECTION_REFERENCE_LOAD_N
        * MAST_FULL_REACH_M**3
        / (3.0 * DEFLECTION_REFERENCE_M)
    )


def deflection_budget() -> DeflectionBudget:
    """Return the deflection against the window that has to absorb it."""
    return DeflectionBudget(
        reference_deflection_m=DEFLECTION_REFERENCE_M,
        reference_load_n=DEFLECTION_REFERENCE_LOAD_N,
        effective_bending_stiffness_n_m2=effective_bending_stiffness_n_m2(),
        operating_window_m=OPERATING_WINDOW_M,
        deflection_over_window=DEFLECTION_REFERENCE_M / OPERATING_WINDOW_M,
    )


def wind_limit() -> WindLimit:
    """Return the wind speed at which the deflection equals the whole window."""
    stiffness = effective_bending_stiffness_n_m2()
    tip_load = WIND_REFERENCE_JOINT_MOMENT_N_M / MAST_FULL_REACH_M
    deflection = tip_load * MAST_FULL_REACH_M**3 / (3.0 * stiffness)
    load_at_window = (
        DEFLECTION_REFERENCE_LOAD_N * OPERATING_WINDOW_M / (DEFLECTION_REFERENCE_M)
    )
    # A transverse deflection grows with the square of the wind speed.
    speed_at_window = WIND_REFERENCE_SPEED_M_S * math.sqrt(load_at_window / tip_load)
    return WindLimit(
        tip_equivalent_load_at_reference_n=tip_load,
        deflection_at_reference_m=deflection,
        load_at_window_n=load_at_window,
        speed_at_window_m_s=speed_at_window,
    )


def angle_sensitivity() -> tuple[AngleSensitivity, ...]:
    """Return the press depth one degree of head angle buys, per elevation."""
    brush = BrushParameters()
    standoff = brush.bristle_length_m - brush.design_compression_m
    rows = []
    for elevation in SENSITIVITY_ELEVATIONS_RAD:
        gradient = -standoff * math.sin(elevation)
        rows.append(
            AngleSensitivity(
                elevation_rad=elevation,
                gap_gradient_m_per_rad=gradient,
                gap_gradient_mm_per_deg=gradient * math.pi / 180.0 * 1000.0,
            )
        )
    return tuple(rows)


def latency_bound() -> LatencyBound:
    """Return the loop a delayed camera may close and the motion it misses."""

    def motion(amplitude: float) -> float:
        return 2.0 * math.pi * WOBBLE_FREQUENCY_HZ * amplitude * CAMERA_LATENCY_S

    return LatencyBound(
        latency_s=CAMERA_LATENCY_S,
        crossover_hz=PHASE_MARGIN_RAD / (2.0 * math.pi * CAMERA_LATENCY_S),
        window_amplitude_motion_m=motion(OPERATING_WINDOW_M),
        deflection_amplitude_motion_m=motion(DEFLECTION_REFERENCE_M),
    )


def observability() -> tuple[MarkerObservability, ...]:
    """Return the lateral constraints each marker count gives one axis."""
    rows = []
    for per_section in (1, 2):
        count = per_section * MAST_SECTION_COUNT
        rows.append(
            MarkerObservability(
                markers_per_section=per_section,
                marker_count=count,
                elastic_degrees_per_axis=ELASTIC_STATION_COUNT,
                redundancy=count - ELASTIC_STATION_COUNT,
            )
        )
    return tuple(rows)


def resolution() -> tuple[MarkerResolution, ...]:
    """Return the lateral distance one pixel and one centroid represent."""
    pixel_angle = CAMERA_HORIZONTAL_FOV_RAD / CAMERA_HORIZONTAL_PIXELS
    return tuple(
        MarkerResolution(
            range_m=distance,
            pixel_angle_rad=pixel_angle,
            metres_per_pixel_m=pixel_angle * distance,
            metres_per_centroid_m=(
                pixel_angle * distance * CAMERA_CENTROID_PIXEL_FRACTION
            ),
        )
        for distance in RESOLUTION_RANGES_M
    )


def settling() -> tuple[SettlingTime, ...]:
    """Return the settling time at the simulated and the material damping."""
    rows = []
    for ratio in (SIMULATED_DAMPING_RATIO, CARBON_DAMPING_RATIO):
        rows.append(
            SettlingTime(
                damping_ratio=ratio,
                frequency_hz=WOBBLE_FREQUENCY_HZ,
                settling_time_s=math.log(1.0 / SETTLING_FRACTION)
                / (ratio * 2.0 * math.pi * WOBBLE_FREQUENCY_HZ),
            )
        )
    return tuple(rows)


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the tables after writing the cache",
    )
    arguments = parser.parse_args(argv)

    results = BrushPoseResults(
        derived_at=date.today(),
        deflection=deflection_budget(),
        wind=wind_limit(),
        angle_sensitivity=angle_sensitivity(),
        latency=latency_bound(),
        observability=observability(),
        resolution=resolution(),
        settling=settling(),
        marker_geometry=marker_geometry(),
    )
    Path(__file__).with_name("results.json").write_text(
        results.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    if arguments.show:
        from hardware.brush_pose.report import show

        show(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
