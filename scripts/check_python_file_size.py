"""Enforce the repository's Python source file-size limits."""

from __future__ import annotations

import argparse
import subprocess
from collections.abc import Sequence
from pathlib import Path

WARNING_LINE_COUNT = 800
ERROR_LINE_COUNT = 1200
EXCLUDED_TOP_LEVEL_DIRECTORIES = frozenset({"generated", "vendor", "vendored"})


def count_lines(path: Path) -> int:
    """Return the number of text lines in *path*."""
    with path.open(encoding="utf-8") as source_file:
        return sum(1 for _ in source_file)


def check_files(paths: Sequence[Path]) -> int:
    """Print size findings and return a process-compatible exit status."""
    has_error = False

    for path in paths:
        line_count = count_lines(path)
        if line_count >= ERROR_LINE_COUNT:
            print(
                f"ERROR: {path} has {line_count} lines; "
                f"the limit is {ERROR_LINE_COUNT - 1}."
            )
            has_error = True
        elif line_count >= WARNING_LINE_COUNT:
            print(
                f"WARNING: {path} has {line_count} lines; "
                f"consider splitting it before it reaches {ERROR_LINE_COUNT}."
            )

    return 1 if has_error else 0


def tracked_python_files(repository: Path) -> tuple[Path, ...]:
    """Return governed Python files tracked by the repository."""
    result = subprocess.run(
        ("git", "ls-files", "-z"),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    paths = (Path(item) for item in result.stdout.decode().split("\0") if item)
    return tuple(
        repository / path
        for path in paths
        if path.suffix == ".py"
        and (not path.parts or path.parts[0] not in EXCLUDED_TOP_LEVEL_DIRECTORIES)
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Parse file paths supplied by pre-commit and check their sizes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all-tracked",
        action="store_true",
        help="check every tracked Python file except documented exclusions",
    )
    parser.add_argument("paths", nargs="*", type=Path)
    arguments = parser.parse_args(argv)
    if arguments.all_tracked and arguments.paths:
        parser.error("--all-tracked cannot be combined with explicit paths")
    if arguments.all_tracked:
        return check_files(tracked_python_files(Path.cwd()))
    if not arguments.paths:
        parser.error("provide Python paths or use --all-tracked")
    return check_files(arguments.paths)


if __name__ == "__main__":
    raise SystemExit(main())
