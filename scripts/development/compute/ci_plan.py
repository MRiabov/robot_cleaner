"""Classify changed paths into authoritative CI tiers."""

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


@dataclass(frozen=True)
class CiPlan:
    """Tier decisions derived from one immutable changed-path set."""

    code: bool
    environment_generation: bool
    genesis: bool
    full: bool


def plan_changed_paths(
    paths: Iterable[str], *, authoritative_full: bool = False
) -> CiPlan:
    """Route owned paths while keeping documentation-only changes test-free."""
    changed = tuple(path.strip() for path in paths if path.strip())
    full = authoritative_full or _matches_any(changed, _FULL_PATTERNS)
    code_paths = tuple(
        path
        for path in changed
        if not (path == "docs" or path.startswith("docs/") or path.endswith(".md"))
    )
    code = bool(code_paths) or full
    environment_generation = full or _matches_any(changed, _ENVIRONMENT_PATTERNS)
    genesis = full or any(
        not (
            path.startswith("tests/general/")
            or path.startswith("scripts/development/compute/")
        )
        for path in code_paths
    )
    return CiPlan(
        code=code,
        environment_generation=environment_generation,
        genesis=genesis,
        full=full,
    )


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
    print(f"genesis={str(plan.genesis).lower()}")
    print(f"full={str(plan.full).lower()}")
    print("shards=[0,1,2,3]" if plan.full else "shards=[0]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
