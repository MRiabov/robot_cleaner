"""Human-readable output for the outrigger stance derivation.

`derive.py` writes `results.json` and imports this module only when `--show`
is passed.
"""

from __future__ import annotations

from hardware.stability.models import OutriggerStanceResults, StanceSweep
from robot_cleaner.simulation.hardware_definition.mass_components import MassComponents


def mm(value_m: float) -> str:
    """Return a length in millimetres, signed."""
    return f"{value_m * 1000:+7.1f} mm"


def describe(
    components: MassComponents, minimum_load_n: float, stance: OutriggerStanceResults
) -> None:
    """Print every input and where it came from, then the derived values."""
    print("inputs")
    print(
        f"  base and tank    {stance.base_mass_kg:8.3f} kg   "
        f"built from {len(components.components)} mass components"
    )
    print(f"  support pose     {stance.support_pose_m:8.3f} m   hardware ADR 09 and 14")
    print(f"  pad minimum load {minimum_load_n:8.1f} N   stability parameters")
    print()
    print("derived")
    print(f"  first pad contact       {stance.contact_extension_m:8.3f} m extension")
    print(f"  pad drop at support     {mm(stance.pad_drop_at_support_m)}")
    print(f"  pad drop before mount   {mm(stance.pad_drop_before_mount_m)}")
    print(f"  preload compression     {mm(stance.preload_compression_m)}")
    print(f"  built mount raise       {mm(stance.built_mount_raise_m)}")
    print(f"  mount raise residual    {mm(stance.mount_raise_m)}")
    print(f"  pad x at contact        {stance.pad_x_at_contact_m:8.3f} m")
    print(f"  pad x at support        {stance.pad_x_at_support_m:8.3f} m")
    print(f"  front wheel x           {stance.front_wheel_x_m:8.3f} m")
    print(f"  stowed pad below floor  {mm(stance.stowed_pad_below_chassis_m)}")
    print()


def print_sweep(sweep: StanceSweep) -> None:
    """Print one mount height's stance at every deployment."""
    print(f"mount raise {sweep.mount_raise_m * 1000:+7.1f} mm")
    print(
        f"{'cmd':>6} {'meas':>6} {'clear':>9} {'load':>7} "
        f"{'rise':>9} {'pitch':>8} {'front':>7} {'rear':>7}"
    )
    for row in sweep.rows:
        print(
            f"{row.extension_m:>6.3f} {row.measured_extension_m:>6.3f} "
            f"{mm(row.pad_clearance_m)} {row.pad_load_n:>7.1f} "
            f"{mm(row.chassis_rise_m)} {row.pitch_deg:>+8.2f} "
            f"{row.front_wheel_load_n:>7.1f} {row.rear_wheel_load_n:>7.1f}"
        )
    print()


def show(
    components: MassComponents, minimum_load_n: float, stance: OutriggerStanceResults
) -> None:
    """Print the inputs and both sweeps."""
    describe(components, minimum_load_n, stance)
    print_sweep(stance.before_mount)
    print_sweep(stance.built)
