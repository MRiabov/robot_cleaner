"""Human-readable output for the mast kinematics derivation.

`derive.py` writes `results.json` and imports this module only when `--show` is
passed.
"""

from __future__ import annotations

from hardware.mechanism.models import MastKinematicsResults


def mm(value_m: float) -> str:
    """Return a length in millimetres, signed."""
    return f"{value_m * 1000:+7.1f} mm"


def show(results: MastKinematicsResults) -> None:
    """Print the turret geometry and the per-yaw table."""
    print("measured")
    print(f"  pivot              {results.pivot_world_frame}")
    print(f"  turret anchor      {results.yaw_axis_point_world_frame}")
    print(f"  turret direction   {results.yaw_axis_direction_world_frame}")
    print(f"  pivot off the axis {results.pivot_offset_m:8.4f} m")
    print(f"  reference yaw      {results.reference_yaw_rad:+8.3f} rad")
    print()
    print(f"{'yaw':>6} {'pivot held':>12} {'pivot turned':>13}")
    for row in results.rows:
        print(
            f"{row.yaw_rad:>+6.2f} {mm(row.fixed_pivot_error_m):>12} "
            f"{mm(row.turned_pivot_error_m):>13}"
        )
