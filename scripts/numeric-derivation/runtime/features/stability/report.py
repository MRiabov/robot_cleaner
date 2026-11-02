"""Human-readable output for the stability parameter audit.

`derive.py` writes `results.json` and imports this module only when `--show`
is passed.
"""

from __future__ import annotations

from runtime.features.stability.models import (
    Setting,
    SettingScope,
    StabilityResults,
)


def print_settings(title: str, rows: tuple[Setting, ...]) -> None:
    """Print one table of settings."""
    print(title)
    print(f"{'setting':<26} {'declared':<40} {'study':<40} where it came from")
    for row in rows:
        print(f"{row.name:<26} {row.declared:<40} {row.study:<40} {row.origin}")
    print()


def show(results: StabilityResults) -> None:
    """Print the two tables."""
    physical = tuple(
        setting
        for setting in results.settings
        if setting.scope is SettingScope.PHYSICAL
    )
    declared = tuple(
        setting
        for setting in results.settings
        if setting.scope is SettingScope.DECLARED
    )
    print(f"parameter revision: {results.parameter_revision}")
    print(f"study revision: {results.study_revision}")
    print()
    print_settings("physical settings", physical)
    print_settings("declared assumptions", declared)
