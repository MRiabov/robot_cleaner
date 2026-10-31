from pathlib import Path

from scripts.development.checks.docs.check_todo_ledgers import _ledger_problems

INDEX = """# Todo

## Ledgers

| Area | Ledger |
| --- | --- |
| Demo | [features/demo/todo.md](../features/demo/todo.md) |
| Implementation naming | [implementation-naming.md](implementation-naming.md) |
"""

LEDGER = """# Demo todo

Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| An action | Do the thing. | The behaviour |
"""

DEBT = """# Implementation naming

Part of [the todo index](README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| A rename | Rename it. | A stable name |
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def build_docs(root: Path) -> Path:
    docs = root / "docs"
    write(docs / "todo" / "README.md", INDEX)
    write(docs / "features" / "demo" / "todo.md", LEDGER)
    write(docs / "todo" / "implementation-naming.md", DEBT)
    return docs


def test_an_indexed_ledger_and_debt_document_pass(tmp_path: Path) -> None:
    assert _ledger_problems(build_docs(tmp_path)) == []


def test_a_debt_document_outside_the_index_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "todo" / "gates.md", DEBT)

    problems = _ledger_problems(docs)

    assert any("docs/todo/gates.md is not indexed" in problem for problem in problems)


def test_a_debt_document_without_the_table_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "todo" / "implementation-naming.md", "# Implementation naming\n")

    problems = _ledger_problems(docs)

    assert any("has no ledger table" in problem for problem in problems)


def test_a_ledger_that_links_another_file_instead_of_the_index_fails(
    tmp_path: Path,
) -> None:
    docs = build_docs(tmp_path)
    write(
        docs / "todo" / "gates.md",
        DEBT.replace(
            "Part of [the todo index](README.md).",
            "Part of [the todo index](../docs-conventions.md).",
        ),
    )
    write(
        docs / "todo" / "README.md",
        INDEX.replace(
            "| Implementation naming | [implementation-naming.md](implementation-naming.md) |",
            "| Implementation naming | [implementation-naming.md](implementation-naming.md) |\n"
            "| Gates | [gates.md](gates.md) |",
        ),
    )

    problems = _ledger_problems(docs)

    assert any("does not link the todo index" in problem for problem in problems)
