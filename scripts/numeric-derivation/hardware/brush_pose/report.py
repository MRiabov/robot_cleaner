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
    print()
    geometry = results.marker_geometry
    print("marker geometry")
    print(
        f"  camera {_vector(geometry.camera_position_robot_m)}"
        f"  pivot {_vector(geometry.pivot_robot_m)}"
    )
    print(
        f"  reach {geometry.reach_m:4.1f} m  elevation"
        f" {geometry.elevation_rad:5.3f} rad  home yaw/pitch"
        f" {geometry.home_yaw_rad * 180 / 3.141592653589793:6.2f}"
        f" / {geometry.home_pitch_rad * 180 / 3.141592653589793:6.2f} deg"
    )
    spot = geometry.spot
    print(
        f"  spot: {spot.emitter_diameter_m * 1000:.1f} mm emitter,"
        f" {spot.focal_length_px:.0f} px focal,"
        f" {spot.pixel_angle_rad * 1000:.2f} mrad/px"
    )
    print(f"{'reach':>10} {'range':>8} {'spot':>8}")
    for row in spot.rows:
        print(
            f"{row.reach_m:>10.1f} {row.camera_range_m:>8.2f}"
            f" {row.spot_diameter_px:>7.2f}px"
        )
    for group in (geometry.rear_face, geometry.bottom_face):
        print(
            f"  {group.face.value:>6} incidence {group.incidence_deg:5.1f} deg"
            f"  image spread {group.image_spread_px:5.1f} px"
        )
        for marker in group.markers:
            print(
                f"         {marker.marker_id:7} {_vector(marker.head_position_m)}"
                f" -> ({marker.pixel[0]:6.1f}, {marker.pixel[1]:6.1f}) px"
            )
    translation = geometry.translation
    print(
        f"  translation solve, rotation error {translation.rotation_error_deg:3.1f} deg"
    )
    for group in translation.groups:
        print(
            f"    {group.face.value:>6}: span {group.group_span_x_m:4.2f} x"
            f" {group.group_span_y_m:4.2f} m, rotation bias"
            f" {group.rotation_bias_mm:4.2f} mm"
        )
        print(
            f"{'reach':>10} {'px':>5} {'gap':>8} {'lateral':>8}"
            f" {'along':>8} {'cond':>8}"
        )
        for row in group.rows:
            print(
                f"{row.range_m:>10.1f} {row.centroid_px:>5.1f}"
                f" {row.gap_sigma_mm:>7.2f}mm {row.lateral_sigma_mm:>7.2f}mm"
                f" {row.along_pane_sigma_mm:>7.2f}mm {row.condition_number:>8.1f}"
            )
    beam = geometry.beam_fit
    print(
        f"  beam fit: {beam.station_count} stations,"
        f" {beam.parameter_count} load parameters"
    )
    print(f"{'reach':>10} {'px':>5} {'shape':>8} {'head':>8} {'fused':>8}")
    for row in beam.rows:
        print(
            f"{row.range_m:>10.1f} {row.centroid_px:>5.1f}"
            f" {row.shape_gap_sigma_mm:>7.2f}mm {row.head_gap_sigma_mm:>7.2f}mm"
            f" {row.fused_gap_sigma_mm:>7.2f}mm"
        )


def _vector(values: tuple[float, float, float]) -> str:
    return f"({values[0]:6.3f}, {values[1]:6.3f}, {values[2]:6.3f})"
