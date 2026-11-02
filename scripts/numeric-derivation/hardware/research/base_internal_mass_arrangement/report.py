"""Human-readable output for the packaging study's derivation.

`derive.py` writes `results.json` and imports this module only when `--show`
is passed.
"""

from __future__ import annotations

from hardware.research.base_internal_mass_arrangement.models import MassResults


def show(results: MassResults) -> None:
    """Print the derived values in the units the document uses."""
    x_m, y_m, z_m = results.base_center_m
    tank_x, tank_y, tank_z = results.tank_center_m
    print(f"study revision: {results.revision}")
    print(f"base mass:      {results.base_mass_kg:.3f} kg")
    print(
        f"base centre:    ({x_m * 1000:+.1f}, {y_m * 1000:+.1f}, {z_m * 1000:+.1f}) mm"
    )
    print(f"tank water:     {results.tank_mass_kg:.3f} kg")
    print(
        f"tank centre:    ({tank_x * 1000:+.1f}, {tank_y * 1000:+.1f}, "
        f"{tank_z * 1000:+.1f}) mm"
    )
