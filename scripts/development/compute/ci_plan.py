from __future__ import annotations

import argparse
import fnmatch
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

_FULL_PATTERNS = (
    ".github/workflows/**",
    "Justfile",
    "pyproject.toml",
    "uv.lock",
    "tests/conftest.py",
)
_ENVIRONMENT_PATTERNS = (
    "tests/environment_generation/**",
    "src/robot_cleaner/contracts/**",
    "src/robot_cleaner/scene/**",
    "src/robot_cleaner/simulation/environment/**",
    "src/robot_cleaner/simulation/assets/**",
    "src/robot_cleaner/simulation/bindings/**",
    "src/robot_cleaner/simulation/evaluation/**",
    "src/robot_cleaner/simulation/openusd/**",
    "src/robot_cleaner/orchestration/qualification/**",
    "config/assets/**",
    "config/procedural-environments/**",
    "scripts/assets/**",
    "scripts/environment/**",
    "scripts/qualification/**",
)
_ROBOTICS_PATTERNS = (
    "tests/genesis/robot/**",
    "tests/rendering/robot/**",
    "src/robot_cleaner/simulation/genesis/robot/**",
)


@dataclass(frozen=True)
class CiPlan:
    code: bool
    environment_generation: bool
    genesis: bool
    robotics: bool
    full: bool


def plan_changed_paths(
    paths: Iterable[str], *, authoritative_full: bool = False
) -> CiPlan:
    changed = tuple(path.strip() for path in paths if path.strip())
    full = authoritative_full or _matches_any(changed, _FULL_PATTERNS)
    code_paths = tuple(
        path
        for path in changed
        if not (path == "docs" or path.startswith("docs/") or path.endswith(".md"))
    )
    code = bool(code_paths) or full
    environment_generation = full or _matches_any(changed, _ENVIRONMENT_PATTERNS)
    robotics = full or _matches_any(changed, _ROBOTICS_PATTERNS)
    genesis = full or any(
        not (
            path.startswith("tests/general/")
            or path.startswith("scripts/development/compute/")
            or _matches_any((path,), _ROBOTICS_PATTERNS)
        )
        for path in code_paths
    )
    return CiPlan(code, environment_generation, genesis, robotics, full)


def _matches_any(paths: Iterable[str], patterns: Iterable[str]) -> bool:
    return any(
        fnmatch.fnmatchcase(path, pattern) for path in paths for pattern in patterns
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authoritative-full", action="store_true")
    arguments = parser.parse_args(argv)
    plan = plan_changed_paths(
        sys.stdin, authoritative_full=arguments.authoritative_full
    )
    print(f"code={str(plan.code).lower()}")
    print(f"environment_generation={str(plan.environment_generation).lower()}")
    lanes = ("[]", '["genesis"]', '["robotics"]', '["genesis","robotics"]')
    print(f"simulation_lanes={lanes[plan.genesis + 2 * plan.robotics]}")
    print(f"full={str(plan.full).lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
