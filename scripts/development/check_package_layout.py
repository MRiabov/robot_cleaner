"""Static ownership rules for the Python, test, and script hierarchy.

The rules keep a path stable when delivery ownership changes, and keep every
implementation module owned by a named responsibility:

- an architecture root holds no loose implementation module;
- no Python filename encodes a delivery milestone;
- a test is nested under the owner package of its tier;
- a simulator module uses domain language and its backend is a package, not a
  flat set of modules beside `__init__.py`.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"
ARCHITECTURE_ROOTS = frozenset(
    {
        "contracts",
        "scene",
        "evaluation",
        "policy",
        "runtime",
        "simulation",
        "orchestration",
    }
)
MILESTONE_NAME = re.compile(r"(?:^|_)(?:m|o|p)\d+_", re.IGNORECASE)
MILESTONE_CODED_MODULE = re.compile(r"(?:m|o|p|q)\d+(?:_.*)?\.py")
TEST_TIERS = ("general", "genesis", "rendering", "qualification")


def _loose_module_problems() -> list[str]:
    """Require every implementation module to have a named responsibility owner."""
    return [
        f"loose architecture module {path.relative_to(REPOSITORY_ROOT).as_posix()}"
        for owner in ARCHITECTURE_ROOTS
        for path in (SOURCE_ROOT / owner).glob("*.py")
        if path.name != "__init__.py"
    ]


def _milestone_filename_problems() -> list[str]:
    """Keep implementation paths stable when milestone ownership changes."""
    return [
        f"milestone-coded Python filename {path.relative_to(REPOSITORY_ROOT).as_posix()}"
        for root_name in ("src", "scripts", "tests")
        for path in (REPOSITORY_ROOT / root_name).rglob("*.py")
        if MILESTONE_NAME.search(path.stem)
    ]


def _test_nesting_problems() -> list[str]:
    """Keep tier configuration shallow while requiring test ownership below it."""
    return [
        f"test without an owner package {path.relative_to(REPOSITORY_ROOT).as_posix()}"
        for tier in TEST_TIERS
        for path in (REPOSITORY_ROOT / "tests" / tier).glob("test_*.py")
    ]


def _simulation_naming_problems() -> list[str]:
    """A simulator module uses domain language, never a milestone code."""
    simulation_root = SOURCE_ROOT / "simulation"
    return [
        f"milestone-coded simulator module {path.relative_to(simulation_root).as_posix()}"
        for path in simulation_root.rglob("*.py")
        if MILESTONE_CODED_MODULE.fullmatch(path.name)
    ]


def _genesis_package_problems() -> list[str]:
    """The Genesis backend is one domain package, not modules beside it."""
    genesis_root = SOURCE_ROOT / "simulation" / "genesis"
    if not genesis_root.is_dir():
        return ["src/robot_cleaner/simulation/genesis is not a package"]
    return [
        f"loose Genesis backend module {path.name}"
        for path in genesis_root.glob("*.py")
        if path.name != "__init__.py"
    ]


def main() -> int:
    problems = (
        _loose_module_problems()
        + _milestone_filename_problems()
        + _test_nesting_problems()
        + _simulation_naming_problems()
        + _genesis_package_problems()
    )
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
