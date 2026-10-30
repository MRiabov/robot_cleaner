"""Enforce size limits for documentation images tracked by the repository."""

from __future__ import annotations

import argparse
import subprocess
from collections.abc import Sequence
from pathlib import Path

PER_FILE_BYTES = 500 * 1024
TOTAL_BYTES = 10 * 1024 * 1024
GOVERNED_DIRECTORY = "docs"
IMAGE_SUFFIXES = frozenset({".gif", ".jpeg", ".jpg", ".png", ".webp"})


def size_in_kilobytes(byte_count: int) -> int:
    """Return *byte_count* rounded to whole kibibytes."""
    return round(byte_count / 1024)


def size_in_megabytes(byte_count: int) -> float:
    """Return *byte_count* in mebibytes rounded to one decimal place."""
    return round(byte_count / (1024 * 1024), 1)


def check_files(paths: Sequence[Path]) -> int:
    """Print image-size findings and return a process-compatible exit status."""
    has_error = False
    total_bytes = 0

    for path in paths:
        byte_count = path.stat().st_size
        total_bytes += byte_count
        if byte_count > PER_FILE_BYTES:
            print(
                f"ERROR: {path} is {size_in_kilobytes(byte_count)} KB; the "
                f"limit is {size_in_kilobytes(PER_FILE_BYTES)} KB. Recompress "
                "it to JPEG or WebP at the size the page shows."
            )
            has_error = True

    if total_bytes > TOTAL_BYTES:
        print(
            f"ERROR: documentation images total "
            f"{size_in_megabytes(total_bytes)} MB; the limit is "
            f"{size_in_megabytes(TOTAL_BYTES)} MB."
        )
        has_error = True

    return 1 if has_error else 0


def tracked_docs_images(repository: Path) -> tuple[Path, ...]:
    """Return documentation images tracked by the repository."""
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
        if path.suffix.lower() in IMAGE_SUFFIXES
        and path.parts
        and path.parts[0] == GOVERNED_DIRECTORY
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Parse image paths supplied by pre-commit and check their sizes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all-tracked",
        action="store_true",
        help="check every documentation image tracked by the repository",
    )
    parser.add_argument("paths", nargs="*", type=Path)
    arguments = parser.parse_args(argv)
    if arguments.all_tracked and arguments.paths:
        parser.error("--all-tracked cannot be combined with explicit paths")
    if arguments.all_tracked:
        return check_files(tracked_docs_images(Path.cwd()))
    if not arguments.paths:
        parser.error("provide image paths or use --all-tracked")
    return check_files(arguments.paths)


if __name__ == "__main__":
    raise SystemExit(main())
