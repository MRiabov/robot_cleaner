"""Where the P0 machine's parameter files live.

One directory holds them, so the policy, the runtime, the mechanism build, and
the derivations find the same files through the same functions instead of each
spelling the path itself.
"""

from __future__ import annotations

from pathlib import Path

_PARAMETERS_ROOT = Path(__file__).resolve().parents[3] / "config"


def stability_parameters_path() -> Path:
    """Return the checked-in stability parameter set."""
    return _PARAMETERS_ROOT / "stability" / "p0-feasibility-v1.json"


def mass_components_path() -> Path:
    """Return the checked-in list of the machine's mass components."""
    return _PARAMETERS_ROOT / "hardware" / "mass-components.json"
