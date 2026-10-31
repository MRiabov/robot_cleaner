"""Enforce the repository's directory fan-out limit.

A governed directory holds at most ten entries: its tracked files and its
tracked immediate child directories. A child named `images` is not counted,
because it is a flat asset set rather than a group of peers. The workspace root
and the `docs/` root are exempt: the tree below them is the map, not a group of
features. `docs/simulation/scene/features/` holds one entry per scene content
feature and may reach fifteen.

A directory that is already larger is listed in `GRANDFATHERED` with its current
size and the plan that dissolves it. The recorded size never rises: a change
that adds an entry to a grandfathered directory nests it first. Lower the number
when the directory shrinks, and delete the entry once it reaches the limit.

The rule and its table are in
[docs conventions](../../../docs/docs-conventions.md#size). The check is a
repository check, not a product test: it runs as its own script, from a
pre-commit hook and from the CI `quality` job.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import subprocess
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]

FANOUT_LIMIT = 10
FEATURE_CONTAINER_LIMIT = 15
FEATURE_CONTAINERS = frozenset({"docs/simulation/scene/features"})
EXEMPT_DIRECTORIES = frozenset({"", "docs"})
UNCOUNTED_DIRECTORY_NAMES = frozenset({"images"})
EXCLUDED_TOP_LEVEL_DIRECTORIES = frozenset({"generated", "vendor", "vendored"})


@dataclass(frozen=True)
class GrandfatheredDirectory:
    """A directory that is over the limit today and must not grow."""

    path: str
    entries: int
    reason: str


GRANDFATHERED: tuple[GrandfatheredDirectory, ...] = (
    GrandfatheredDirectory(
        path="tests/environment_generation",
        entries=34,
        reason="one flat tier directory until the restructure gives tests the feature tree",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/environment/residential/generation/site",
        entries=27,
        reason="dissolved into simulation/scene by code restructure PR 9",
    ),
    GrandfatheredDirectory(
        path="tests/general/simulation",
        entries=15,
        reason="one flat tier directory until the restructure gives tests the feature tree",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/openusd",
        entries=19,
        reason="moves under simulation/infrastructure in code restructure PR 9",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/genesis/environment/review",
        entries=16,
        reason="Genesis is frozen and deleted by MJ-5, so it is not restructured",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/genesis/environment",
        entries=16,
        reason="Genesis is frozen and deleted by MJ-5, so it is not restructured",
    ),
    GrandfatheredDirectory(
        path="docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages",
        entries=16,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/genesis/runtime",
        entries=15,
        reason="Genesis is frozen and deleted by MJ-5, so it is not restructured",
    ),
    GrandfatheredDirectory(
        path="docs/simulation/scene/reference/procedural-environments/tralee-residential-frontages",
        entries=14,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="scripts/robot",
        entries=12,
        reason="developer-loop PR 2 deletes most of scripts/ and re-homes the rest",
    ),
    GrandfatheredDirectory(
        path="scripts/qualification",
        entries=12,
        reason="developer-loop PR 2 deletes most of scripts/ and re-homes the rest",
    ),
    GrandfatheredDirectory(
        path="docs/simulation/scene/reference/procedural-environments/dublin-residential-streets",
        entries=12,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="docs/simulation/scene/reference/procedural-environments/tralee-residential-streets",
        entries=12,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation",
        entries=11,
        reason="PR 7 adds the scene nested epic; PR 9 dissolves adapters, environment, and evaluation",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/environment/residential/generation/architecture",
        entries=11,
        reason="moves into simulation/scene by code restructure PR 9",
    ),
)


def tracked_directory_entries(repository: Path) -> dict[str, frozenset[str]]:
    """Return the immediate tracked children of every tracked directory."""
    tracked = subprocess.run(
        ("git", "ls-files", "-z"),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    children: defaultdict[str, set[str]] = defaultdict(set)
    for raw_path in tracked.stdout.decode().split("\0"):
        if not raw_path:
            continue
        parts = PurePosixPath(raw_path).parts
        if parts[0] in EXCLUDED_TOP_LEVEL_DIRECTORIES:
            continue
        for depth in range(len(parts)):
            children["/".join(parts[:depth])].add(parts[depth])
    return {directory: frozenset(names) for directory, names in children.items()}


def fanout_count(children: frozenset[str]) -> int:
    """Return the entries that count against a directory's limit."""
    return len(children - UNCOUNTED_DIRECTORY_NAMES)


def is_exempt(path: str) -> bool:
    """Return whether a directory is outside the limit."""
    return path in EXEMPT_DIRECTORIES or (
        PurePosixPath(path).name in UNCOUNTED_DIRECTORY_NAMES
    )


def grandfathered_limits() -> dict[str, int]:
    """Return the recorded size of every grandfathered directory."""
    return {directory.path: directory.entries for directory in GRANDFATHERED}


def fanout_limit(path: str, grandfathered: Mapping[str, int]) -> int:
    """Return the entry count a directory may hold."""
    if path in grandfathered:
        return grandfathered[path]
    if path in FEATURE_CONTAINERS:
        return FEATURE_CONTAINER_LIMIT
    return FANOUT_LIMIT


def violations(
    entries: Mapping[str, frozenset[str]],
    grandfathered: Mapping[str, int] | None = None,
) -> list[str]:
    """Return every governed directory that holds more entries than it allows."""
    limits = grandfathered_limits() if grandfathered is None else grandfathered
    return [
        f"{path} holds {fanout_count(names)} entries and allows "
        f"{fanout_limit(path, limits)}: {sorted(names)}"
        for path, names in sorted(entries.items())
        if not is_exempt(path) and fanout_count(names) > fanout_limit(path, limits)
    ]


def record_problems(
    entries: Mapping[str, frozenset[str]],
    records: Sequence[GrandfatheredDirectory] = GRANDFATHERED,
) -> list[str]:
    """Return every grandfathered record that is stale, missing, or redundant."""
    problems = [
        f"{record.path} holds {fanout_count(entries[record.path])} entries; "
        "delete these from GRANDFATHERED"
        for record in records
        if record.path in entries and fanout_count(entries[record.path]) <= FANOUT_LIMIT
    ]
    problems.extend(
        f"{record.path} is gone; delete these from GRANDFATHERED"
        for record in records
        if record.path not in entries
    )
    problems.extend(
        f"{record.path} is already allowed a larger limit; delete the record"
        for record in records
        if is_exempt(record.path) or record.path in FEATURE_CONTAINERS
    )
    return problems


def main() -> int:
    """Check the tracked tree and report every violation."""
    entries = tracked_directory_entries(REPOSITORY_ROOT)
    problems = violations(entries) + record_problems(entries)
    if not problems:
        return 0
    print("nest the entries into child directories:", file=sys.stderr)
    print("\n".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
