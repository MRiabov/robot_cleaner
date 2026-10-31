"""The owner-action ledgers stay beside their features and remain indexed."""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[3]
DOCS_ROOT = REPOSITORY_ROOT / "docs"
INDEX = DOCS_ROOT / "todo" / "README.md"
LEDGER_HEADER = "| Item | Owner action | Blocks |"
INDEX_HEADER = "| Area | Ledger |"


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


def _indexed_ledgers() -> set[Path]:
    text = INDEX.read_text(encoding="utf-8")
    assert INDEX_HEADER in text
    targets: set[Path] = set()
    for line in text.splitlines():
        if not line.startswith("| ") or line.startswith("| Area "):
            continue
        if line.startswith("| --- "):
            continue
        cells = _cells(line)
        assert len(cells) == 2
        match = re.search(r"\]\(([^)#]+)", cells[1])
        assert match is not None
        targets.add((INDEX.parent / match.group(1)).resolve())
    return targets


def test_the_central_readme_is_an_index_and_holds_no_actions() -> None:
    text = INDEX.read_text(encoding="utf-8")

    assert INDEX_HEADER in text
    assert LEDGER_HEADER not in text


def test_every_feature_ledger_is_indexed_and_every_index_entry_exists() -> None:
    discovered = {path.resolve() for path in _ledgers()}

    assert _indexed_ledgers() == discovered


def test_every_ledger_holds_one_well_formed_table() -> None:
    items: list[str] = []
    for path in _ledgers():
        text = path.read_text(encoding="utf-8")
        assert LEDGER_HEADER in text, path
        assert re.search(
            r"Part of\s+\[the todo index\]\([^)]*todo/README\.md\)", text
        ), path
        rows = _data_rows(text)
        assert rows, path
        for row in rows:
            assert len(row) == 3, (path, row)
            assert all(row), (path, row)
            items.append(row[0])

    assert len(items) == len(set(items)), "an owner action is recorded twice"
