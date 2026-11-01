"""The base install stays free of simulator, render, and data model dependencies.

`pyproject.toml` owns the split: the base `dependencies` list must not pull a
simulator, render, or data model stack, and each heavy capability must live in the
extra that names it.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
PYPROJECT = REPOSITORY_ROOT / "pyproject.toml"
PACKAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")
EXTRAS = frozenset({"ml", "mujoco", "render", "sim"})
HEAVY_DEPENDENCIES = frozenset(
    {
        "genesis-world",
        "huggingface-hub",
        "mujoco",
        "openimageio",
        "pymeshlab",
        "rtree",
        "seaborn",
        "torch",
        "usd-core",
    }
)
OWNED_DEPENDENCIES = {
    "sim": frozenset({"genesis-world"}),
    "mujoco": frozenset({"mujoco"}),
    "ml": frozenset({"huggingface-hub", "torch"}),
    "render": frozenset({"openimageio", "pymeshlab", "rtree", "usd-core"}),
}


def _dependency_names(requirements: list[str]) -> set[str]:
    return {
        match.group(0).lower()
        for requirement in requirements
        if (match := PACKAGE_NAME.match(requirement)) is not None
    }


def _project_dependencies() -> tuple[set[str], dict[str, set[str]]]:
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    return (
        _dependency_names(project["dependencies"]),
        {
            extra: _dependency_names(requirements)
            for extra, requirements in project["optional-dependencies"].items()
        },
    )


def _base_install_problems(base: set[str], extras: dict[str, set[str]]) -> list[str]:
    """A base install must not pull a simulator, render, or data model runtime."""
    problems = [
        f"pyproject.toml declares unexpected extra {extra!r}"
        for extra in sorted(set(extras) - EXTRAS)
    ]
    problems.extend(
        f"base dependencies pull heavy dependency {dependency!r}"
        for dependency in sorted(base & HEAVY_DEPENDENCIES)
    )
    return problems


def _extra_ownership_problems(extras: dict[str, set[str]]) -> list[str]:
    """Each heavy capability is fetched only by the extra that owns it."""
    return [
        f"extra {extra!r} is missing {dependency!r}"
        for extra, dependencies in OWNED_DEPENDENCIES.items()
        for dependency in sorted(dependencies - extras.get(extra, set()))
    ]


def main() -> int:
    base, extras = _project_dependencies()
    problems = _base_install_problems(base, extras) + _extra_ownership_problems(extras)
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
