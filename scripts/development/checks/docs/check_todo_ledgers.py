"""The owner-action ledgers stay beside their features and remain indexed.

Each feature, epic, or cross-cutting area owns one `todo.md` with a single
`Item | Owner action | Blocks` table. `docs/todo/README.md` is an index with no
actions, and it points at every ledger. Debt that belongs to no single owner is
a document beside that index, in the same table.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
DOCS_ROOT = REPOSITORY_ROOT / "docs"
LEDGER_HEADER = "| Item | Owner action | Blocks |"
INDEX_HEADER = "| Area | Ledger |"
LEDGER_BACKLINK = re.compile(r"Part of\s+\[the todo index\]\(([^)]+)\)")
INDEX_LINK = re.compile(r"\]\(([^)#]+)")


def _relative(path: Path, docs_root: Path) -> str:
    return path.relative_to(docs_root.parent).as_posix()


def _index(docs_root: Path) -> Path:
    return docs_root / "todo" / "README.md"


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


def _ledgers(docs_root: Path) -> list[Path]:
    """Every ledger: one per owner, plus the cross-cutting debt documents."""
    beside_owners = sorted(docs_root.rglob("todo.md"))
    cross_cutting = sorted(
        path
        for path in (docs_root / "todo").glob("*.md")
        if path.name not in {"README.md", "ADR.md"}
    )
    return beside_owners + cross_cutting


def _links_index(path: Path, text: str, docs_root: Path) -> bool:
    """A ledger names the todo index and its link resolves to that index."""
    match = LEDGER_BACKLINK.search(text)
    if match is None:
        return False
    return (path.parent / match.group(1)).resolve() == _index(docs_root).resolve()


def _index_and_entry_problems(docs_root: Path) -> tuple[set[Path], list[str]]:
    """Return the indexed ledgers and every malformed index row."""
    index = _index(docs_root)
    text = index.read_text(encoding="utf-8")
    problems: list[str] = []
    if INDEX_HEADER not in text:
        problems.append(f"{_relative(index, docs_root)} has no index header")
    if LEDGER_HEADER in text:
        problems.append(f"{_relative(index, docs_root)} holds actions; it is an index")
    targets: set[Path] = set()
    for line in text.splitlines():
        if not line.startswith("| ") or line.startswith(("| Area ", "| --- ")):
            continue
        cells = _cells(line)
        if len(cells) != 2:
            problems.append(
                f"{_relative(index, docs_root)} has a malformed row: {line}"
            )
            continue
        match = INDEX_LINK.search(cells[1])
        if match is None:
            problems.append(f"{_relative(index, docs_root)} row has no link: {line}")
            continue
        targets.add((index.parent / match.group(1)).resolve())
    return targets, problems


def _ledger_problems(docs_root: Path = DOCS_ROOT) -> list[str]:
    """Every ledger is well formed, indexed, and records each action once."""
    indexed, problems = _index_and_entry_problems(docs_root)
    discovered = {path.resolve() for path in _ledgers(docs_root)}
    problems.extend(
        f"{_relative(path, docs_root)} is not indexed"
        for path in sorted(discovered - indexed)
    )
    problems.extend(
        f"{_relative(path, docs_root)} is indexed but missing"
        for path in sorted(indexed - discovered)
    )

    items: list[str] = []
    for path in _ledgers(docs_root):
        text = path.read_text(encoding="utf-8")
        if LEDGER_HEADER not in text:
            problems.append(f"{_relative(path, docs_root)} has no ledger table")
            continue
        if not _links_index(path, text, docs_root):
            problems.append(
                f"{_relative(path, docs_root)} does not link the todo index"
            )
        rows = _data_rows(text)
        if not rows:
            problems.append(f"{_relative(path, docs_root)} has no action rows")
        for row in rows:
            if len(row) != 3 or not all(row):
                problems.append(
                    f"{_relative(path, docs_root)} has a malformed row: {row}"
                )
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
