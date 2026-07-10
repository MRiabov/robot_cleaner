"""Enforce the repository's Python source file-size limits."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

WARNING_LINE_COUNT = 800
ERROR_LINE_COUNT = 1200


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


def main(argv: Sequence[str] | None = None) -> int:
    """Parse file paths supplied by pre-commit and check their sizes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    arguments = parser.parse_args(argv)
    return check_files(arguments.paths)


if __name__ == "__main__":
    raise SystemExit(main())
