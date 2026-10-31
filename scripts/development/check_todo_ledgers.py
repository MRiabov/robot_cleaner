"""The owner-action ledgers stay beside their features and remain indexed.

Each feature, epic, or cross-cutting area owns one `todo.md` with a single
`Item | Owner action | Blocks` table. `docs/todo/README.md` is an index with no
actions, and it points at every ledger.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DOCS_ROOT = REPOSITORY_ROOT / "docs"
INDEX = DOCS_ROOT / "todo" / "README.md"
LEDGER_HEADER = "| Item | Owner action | Blocks |"
INDEX_HEADER = "| Area | Ledger |"
LEDGER_BACKLINK = re.compile(r"Part of\s+\[the todo index\]\([^)]*todo/README\.md\)")
INDEX_LINK = re.compile(r"\]\(([^)#]+)")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split(" | ")]


def _data_rows(text: str) -> list[list[str]]:
    return [
        _cells(line)
        for line in text.splitlines()
        if line.startswith("| ")
        and not line.startswith("| Item ")
        and not line.startswith("| --- ")
        and not line.startswith("| Area ")
    ]


def _ledgers() -> list[Path]:
    return sorted(DOCS_ROOT.rglob("todo.md"))


def _index_and_entry_problems() -> tuple[set[Path], list[str]]:
    """Return the indexed ledgers and every malformed index row."""
    text = INDEX.read_text(encoding="utf-8")
    problems: list[str] = []
    if INDEX_HEADER not in text:
        problems.append(f"{INDEX.relative_to(REPOSITORY_ROOT)} has no index header")
    if LEDGER_HEADER in text:
        problems.append(
            f"{INDEX.relative_to(REPOSITORY_ROOT)} holds actions; it is an index"
        )
    targets: set[Path] = set()
    for line in text.splitlines():
        if not line.startswith("| ") or line.startswith(("| Area ", "| --- ")):
            continue
        cells = _cells(line)
        if len(cells) != 2:
            problems.append(
                f"{INDEX.relative_to(REPOSITORY_ROOT)} has a malformed row: {line}"
            )
            continue
        match = INDEX_LINK.search(cells[1])
        if match is None:
            problems.append(
                f"{INDEX.relative_to(REPOSITORY_ROOT)} row has no link: {line}"
            )
            continue
        targets.add((INDEX.parent / match.group(1)).resolve())
    return targets, problems


def _ledger_problems() -> list[str]:
    """Every ledger is well formed, indexed, and records each action once."""
    indexed, problems = _index_and_entry_problems()
    discovered = {path.resolve() for path in _ledgers()}
    problems.extend(
        f"{path.relative_to(REPOSITORY_ROOT)} is not indexed"
        for path in sorted(discovered - indexed)
    )
    problems.extend(
        f"{path.relative_to(REPOSITORY_ROOT)} is indexed but missing"
        for path in sorted(indexed - discovered)
    )

    items: list[str] = []
    for path in _ledgers():
        relative_path = path.relative_to(REPOSITORY_ROOT)
        text = path.read_text(encoding="utf-8")
        if LEDGER_HEADER not in text:
            problems.append(f"{relative_path} has no ledger table")
            continue
        if not LEDGER_BACKLINK.search(text):
            problems.append(f"{relative_path} does not link the todo index")
        rows = _data_rows(text)
        if not rows:
            problems.append(f"{relative_path} has no action rows")
        for row in rows:
            if len(row) != 3 or not all(row):
                problems.append(f"{relative_path} has a malformed row: {row}")
            else:
                items.append(row[0])

    duplicates = sorted({item for item in items if items.count(item) > 1})
    problems.extend(f"owner action {item!r} is recorded twice" for item in duplicates)
    return problems


def main() -> int:
    problems = _ledger_problems()
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
