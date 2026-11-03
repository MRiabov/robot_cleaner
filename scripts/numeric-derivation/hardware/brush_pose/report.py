"""Human-readable output for the brush-pose derivation.

`derive.py` writes `results.json` and imports this module only when `--show` is
passed.
"""

from __future__ import annotations

from hardware.brush_pose.models import BrushPoseResults


def show(results: BrushPoseResults) -> None:
    """Print the deflection, wind, angle, latency, and marker tables."""
    deflection = results.deflection
    print("deflection")
    print(
        f"  reference          {deflection.reference_deflection_m * 1000:7.1f} mm"
        f" at {deflection.reference_load_n:4.1f} N"
    )
    print(
        "  effective stiffness"
        f" {deflection.effective_bending_stiffness_n_m2:9.1f} N.m^2"
    )
    print(
        f"  operating window   {deflection.operating_window_m * 1000:7.1f} mm"
        f"  ({deflection.deflection_over_window:5.1f}x the deflection)"
    )
    print()
    wind = results.wind
    print("wind")
    print(f"  tip-equivalent load {wind.tip_equivalent_load_at_reference_n:7.2f} N")
    print(f"  deflection at 10 m/s {wind.deflection_at_reference_m * 1000:7.1f} mm")
    print(f"  load at the window   {wind.load_at_window_n * 1000:7.1f} mN")
    print(f"  speed at the window  {wind.speed_at_window_m_s:7.2f} m/s")
    print()
    print(f"{'elevation':>10} {'m/rad':>10} {'mm/deg':>10}")
    for row in results.angle_sensitivity:
        print(
            f"{row.elevation_rad:>10.3f} {row.gap_gradient_m_per_rad:>10.4f} "
            f"{abs(row.gap_gradient_mm_per_deg):>10.3f}"
        )
    print()
    latency = results.latency
    print("latency")
    print(f"  camera             {latency.latency_s * 1000:7.0f} ms")
    print(f"  crossover          {latency.crossover_hz:7.2f} Hz")
    print(
        "  motion in one sample"
        f" {latency.window_amplitude_motion_m * 1000:7.2f} mm at the window"
    )
    print(
        "  motion in one sample"
        f" {latency.deflection_amplitude_motion_m * 1000:7.1f} mm at the"
        " deflection"
    )
    print()
    print(f"{'markers/section':>16} {'markers':>8} {'redundancy':>11}")
    for row in results.observability:
        print(
            f"{row.markers_per_section:>16} {row.marker_count:>8} {row.redundancy:>11}"
        )
    print()
    print(f"{'range':>8} {'mm/px':>8} {'mm/centroid':>12}")
    for row in results.resolution:
        print(
            f"{row.range_m:>8.1f} {row.metres_per_pixel_m * 1000:>8.2f} "
            f"{row.metres_per_centroid_m * 1000:>12.2f}"
        )
    print()
    print(f"{'damping':>8} {'settling':>10}")
    for row in results.settling:
        print(f"{row.damping_ratio:>8.2f} {row.settling_time_s:>9.1f}s")
