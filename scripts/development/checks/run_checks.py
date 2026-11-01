"""Run the repository's read-only checks as one parallel job.

pre-commit runs hooks one at a time, so ten checks that each read the tracked
tree and write nothing pay their run times end to end. This module is the one
hook that runs them instead: every check starts at once as its own process, and
the results print in the order below so their output never interleaves.

A process per check, not a thread: the checks are pure Python and CPU-bound, so
threads in one interpreter would serialize on the GIL.

The mutating hooks run before this one. `ruff format`, `ruff check --fix`, and
`rumdl check --fix` rewrite files, so a check racing them would read the text a
fixer is about to replace.

pytest is deliberately absent: the test tiers belong to CI, and the local gate
proves the repository rather than product behaviour.

Each failing check prints the invocation that reproduces it alone, and
`SKIP=glossary` still skips one, as it did when that check was its own hook.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
from collections.abc import Sequence, Set
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Check:
    """One repository check, named as its pre-commit hook was named."""

    id: str
    name: str
    argv: tuple[str, ...]


# The two long reads come first: with fewer workers than checks, they claim a
# worker before the short ones, so the tail is a sub-second check rather than a
# ten-second one.
CHECKS: tuple[Check, ...] = (
    Check(
        id="dont-say",
        name="Don't say table and code",
        argv=(
            "scripts/development/checks/docs/check_dont_say.py",
            "--all-tracked",
            "--code",
            "--baseline",
            "scripts/development/checks/docs/dont_say_code_baseline.json",
        ),
    ),
    Check(
        id="import-boundaries",
        name="Import boundaries",
        argv=(
            "scripts/development/checks/folder_structure/check_import_boundaries.py",
        ),
    ),
    Check(
        id="glossary",
        name="Glossary",
        argv=("-m", "scripts.development.checks.docs.check_glossary"),
    ),
    Check(
        id="package-structure",
        name="Package structure",
        argv=(
            "-m",
            "scripts.development.checks.folder_structure.check_package_layout",
        ),
    ),
    Check(
        id="directory-fanout",
        name="Directory fan-out",
        argv=("scripts/development/checks/folder_structure/check_directory_fanout.py",),
    ),
    Check(
        id="dependency-extras",
        name="Dependency extras",
        argv=(
            "scripts/development/checks/folder_structure/check_dependency_extras.py",
        ),
    ),
    Check(
        id="todo-ledgers",
        name="Owner-action ledgers",
        argv=("scripts/development/checks/docs/check_todo_ledgers.py",),
    ),
    Check(
        id="docs-structure",
        name="Documentation structure",
        argv=("scripts/development/checks/docs/check_docs_structure.py",),
    ),
    Check(
        id="python-file-size",
        name="Python file-size limits",
        argv=(
            "scripts/development/checks/folder_structure/check_python_file_size.py",
            "--all-tracked",
        ),
    ),
    Check(
        id="docs-image-size",
        name="Documentation image-size limits",
        argv=("scripts/development/checks/docs/check_docs_images.py", "--all-tracked"),
    ),
)


@dataclass(frozen=True)
class CheckResult:
    """What one check wrote and the status it exited with."""

    check: Check
    returncode: int
    output: str


class UnknownCheckError(ValueError):
    """A name that matches no check id."""


def run_check(check: Check) -> CheckResult:
    """Run *check* to the end and capture everything it wrote."""
    completed = subprocess.run(
        (sys.executable, *check.argv),
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return CheckResult(
        check=check,
        returncode=completed.returncode,
        output=completed.stdout + completed.stderr,
    )


def run_checks(
    checks: Sequence[Check],
    workers: int | None = None,
) -> tuple[CheckResult, ...]:
    """Run every check at once and return the results in their given order."""
    if not checks:
        return ()
    worker_count = workers or min(len(checks), os.cpu_count() or 1)
    with ThreadPoolExecutor(max_workers=worker_count) as pool:
        return tuple(pool.map(run_check, checks))


def reproduce(check: Check) -> str:
    """Return the argument list that runs *check* alone."""
    return shlex.join(("uv", "run", "--locked", "python", *check.argv))


def report(results: Sequence[CheckResult], elapsed_seconds: float) -> int:
    """Print one line per check, the failures in full, and a summary."""
    failed = [result for result in results if result.returncode != 0]
    for result in results:
        status = "Failed" if result.returncode else "Passed"
        print(f"{result.check.name} ... {status}")
    for result in failed:
        print(f"\n=== {result.check.name} (exit {result.returncode}) ===")
        print(result.output.rstrip())
        print(f"re-run: {reproduce(result.check)}")
    passed = len(results) - len(failed)
    print(f"\n{passed} of {len(results)} checks passed in {elapsed_seconds:.1f}s.")
    return 1 if failed else 0


def select_checks(names: Sequence[str], skips: Set[str]) -> tuple[Check, ...]:
    """Return the named checks that *skips* does not exclude."""
    wanted = set(names)
    unknown = sorted(wanted - {check.id for check in CHECKS})
    if unknown:
        raise UnknownCheckError(f"no check is named {', '.join(unknown)}")
    return tuple(
        check
        for check in CHECKS
        if (not wanted or check.id in wanted) and check.id not in skips
    )


def skipped_checks() -> set[str]:
    """Read the ids pre-commit's `SKIP` names, so an escape hatch still works."""
    return {
        name.strip() for name in os.environ.get("SKIP", "").split(",") if name.strip()
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "names",
        nargs="*",
        metavar="CHECK",
        help="ids to run; every check by default",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print every check id and exit",
    )
    args = parser.parse_args(argv)
    if args.list:
        for check in CHECKS:
            print(f"{check.id}: {check.name}")
        return 0
    try:
        selected = select_checks(args.names, skipped_checks())
    except UnknownCheckError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        known = ", ".join(check.id for check in CHECKS)
        print(f"known checks: {known}", file=sys.stderr)
        return 2
    if not selected:
        print("every check is skipped.")
        return 0
    started = time.perf_counter()
    results = run_checks(selected)
    return report(results, time.perf_counter() - started)


if __name__ == "__main__":
    raise SystemExit(main())
