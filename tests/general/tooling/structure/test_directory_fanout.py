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
[docs conventions](../../../docs/docs-conventions.md#size).
"""

import subprocess
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field


def repository_root() -> Path:
    """Return the worktree root that holds this test."""
    root = subprocess.run(
        ("git", "rev-parse", "--show-toplevel"),
        cwd=Path(__file__).parent,
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(root.stdout.strip())


REPOSITORY_ROOT = repository_root()

FANOUT_LIMIT = 10
FEATURE_CONTAINER_LIMIT = 15
FEATURE_CONTAINERS = frozenset({"docs/simulation/scene/features"})
EXEMPT_DIRECTORIES = frozenset({"", "docs"})
UNCOUNTED_DIRECTORY_NAMES = frozenset({"images"})
EXCLUDED_TOP_LEVEL_DIRECTORIES = frozenset({"generated", "vendor", "vendored"})


class GrandfatheredDirectory(BaseModel):
    """A directory that is over the limit today and must not grow."""

    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1, max_length=200)
    entries: int = Field(gt=FANOUT_LIMIT, le=100)
    reason: str = Field(min_length=1, max_length=200)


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
        entries=22,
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
        path="docs/reference/procedural-environments/dublin-residential-frontages",
        entries=16,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/genesis/runtime",
        entries=15,
        reason="Genesis is frozen and deleted by MJ-5, so it is not restructured",
    ),
    GrandfatheredDirectory(
        path="tests/general/tooling",
        entries=14,
        reason="one flat tooling directory; the restructure gives each test its feature",
    ),
    GrandfatheredDirectory(
        path="docs/reference/procedural-environments/tralee-residential-frontages",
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
        path="docs/reference/procedural-environments/dublin-residential-streets",
        entries=12,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="docs/reference/procedural-environments/tralee-residential-streets",
        entries=12,
        reason="reference photographs sit beside their README; an images/ child would clear it",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/simulation/environment/residential/generation/architecture",
        entries=11,
        reason="moves into simulation/scene by code restructure PR 9",
    ),
    GrandfatheredDirectory(
        path="src/robot_cleaner/scene/model/residential",
        entries=11,
        reason="moves into simulation/scene by code restructure PR 7",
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


def test_limit_follows_the_rule_table() -> None:
    assert fanout_limit("docs/runtime/features/stability", {}) == FANOUT_LIMIT
    assert fanout_limit("docs/simulation/scene/features", {}) == FEATURE_CONTAINER_LIMIT
    assert fanout_limit("tests/general/tooling", {"tests/general/tooling": 14}) == 14
    assert is_exempt("")
    assert is_exempt("docs")
    assert is_exempt("docs/hardware/images")
    assert not is_exempt("tests/general")


def test_every_directory_stays_within_its_fanout_limit() -> None:
    grandfathered = grandfathered_limits()
    violations = [
        f"{path} holds {fanout_count(names)} entries and allows "
        f"{fanout_limit(path, grandfathered)}: {sorted(names)}"
        for path, names in sorted(tracked_directory_entries(REPOSITORY_ROOT).items())
        if not is_exempt(path)
        and fanout_count(names) > fanout_limit(path, grandfathered)
    ]

    assert not violations, "nest the entries into child directories:\n" + (
        "\n".join(violations)
    )


def test_grandfathered_directory_is_deleted_at_the_limit() -> None:
    entries = tracked_directory_entries(REPOSITORY_ROOT)
    stale = [
        f"{directory.path} holds {fanout_count(entries[directory.path])} entries"
        for directory in GRANDFATHERED
        if directory.path in entries
        and fanout_count(entries[directory.path]) <= FANOUT_LIMIT
    ]

    assert not stale, "delete these from GRANDFATHERED:\n" + "\n".join(stale)


def test_grandfathered_directory_exists() -> None:
    entries = tracked_directory_entries(REPOSITORY_ROOT)
    missing = [
        directory.path for directory in GRANDFATHERED if directory.path not in entries
    ]

    assert not missing, "delete these from GRANDFATHERED:\n" + "\n".join(missing)


def test_grandfathered_directory_is_not_exempt() -> None:
    conflicting = [
        directory.path
        for directory in GRANDFATHERED
        if is_exempt(directory.path) or directory.path in FEATURE_CONTAINERS
    ]

    assert not conflicting, "these are already allowed a larger limit:\n" + "\n".join(
        conflicting
    )


def test_counting_uses_tracked_immediate_entries(tmp_path: Path) -> None:
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    feature = tmp_path / "feature"
    (feature / "deep").mkdir(parents=True)
    (feature / "images").mkdir()
    (feature / "models.py").write_text("", encoding="utf-8")
    (feature / "deep" / "nested.py").write_text("", encoding="utf-8")
    (feature / "images" / "one.webp").write_bytes(b"")
    (feature / "untracked.py").write_text("", encoding="utf-8")
    subprocess.run(
        (
            "git",
            "add",
            "feature/models.py",
            "feature/deep/nested.py",
            "feature/images/one.webp",
        ),
        cwd=tmp_path,
        check=True,
    )

    entries = tracked_directory_entries(tmp_path)

    assert entries[""] == frozenset({"feature"})
    assert entries["feature"] == frozenset({"models.py", "deep", "images"})
    assert fanout_count(entries["feature"]) == 2
    assert fanout_count(entries["feature/deep"]) == 1
