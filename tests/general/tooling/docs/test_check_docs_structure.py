from pathlib import Path

import pytest

from scripts.development.checks.docs.check_docs_structure import (
    FAILURE_LINES,
    WARNING_LINES,
    check_tree,
    main,
)

EPICS_WITH_DECISIONS = ("simulation", "policy", "runtime", "evaluation")
CROSS_CUTTING = (
    "general-architecture",
    "infrastructure",
    "hardware",
    "paper",
    "todo",
)
CROSS_CUTTING_WITH_DECISIONS = tuple(name for name in CROSS_CUTTING if name != "paper")
FEATURE_DOCUMENTS = {
    "README.md": "# Demo\n\n## What this is\n\ndemo\n\n## Read next\n\n- [x](../README.md)\n\n"
    "## Consumes\n\nnone\n\n## Owns\n\nnothing\n",
    "requirements.md": "# Requirements\n\n## Outcome\n\nx\n\n## Requirements\n\nx\n\n"
    "## Acceptance\n\nx\n\n## Out of scope\n\nx\n",
    "data-models.md": "# Data models\n\n## Models\n\nx\n\n## Enums\n\nx\n\n"
    "## Invariants\n\nx\n",
    "ADR.md": "# Decisions\n\n### 01. A decision\n\nx\n",
    "testing.md": "# Testing\n\n## Integration\n\nx\n",
    "file-trees.md": "# Files\n\n## Owned\n\nx\n\n## Documents\n\nx\n\n## Shared\n\nx\n\n"
    "## Generated\n\nx\n",
}


def write(path: Path, text: str = "# Document\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def link_all(docs: Path) -> None:
    """Write the router, linking every document so reachability holds."""
    targets = sorted(
        path.relative_to(docs).as_posix()
        for path in docs.rglob("*.md")
        if path != docs / "README.md"
    )
    bullets = "".join(f"- [{target}]({target})\n" for target in targets)
    write(
        docs / "README.md",
        "# Docs\n\n## What this is\n\nx\n\n## Read next\n\n"
        f"{bullets}\n## Canonical references\n\nx\n",
    )


def build_docs(root: Path) -> Path:
    """Write the smallest tree that satisfies every rule."""
    docs = root / "docs"
    for name in (
        "docs-conventions",
        "development-context",
        "development-plan",
        "development-principles",
        "glossary",
        "prd",
    ):
        write(docs / f"{name}.md", "# Document\n\nNo sections.\n")
    for name in CROSS_CUTTING:
        write(docs / name / "README.md", "# Area\n")
        if name in CROSS_CUTTING_WITH_DECISIONS:
            write(docs / name / "ADR.md", "# Decisions\n")
    for name in EPICS_WITH_DECISIONS:
        write(
            docs / name / "README.md",
            "# Epic\n\n## Closes when\n\nx\n\n## Read next\n\n- [x](../README.md)\n",
        )
        write(docs / name / "ADR.md", "# Decisions\n")
    write(docs / "shared" / "README.md", "# Shared\n")
    write(
        docs / "simulation" / "features" / "README.md",
        "# Features\n\n## Read next\n\n- [demo](demo/README.md)\n",
    )
    for name, text in FEATURE_DOCUMENTS.items():
        write(docs / "simulation" / "features" / "demo" / name, text)
    link_all(docs)
    return docs


def messages(problems: tuple[object, ...]) -> list[str]:
    return [str(problem) for problem in problems]


def test_a_conforming_tree_has_no_problems(tmp_path: Path) -> None:
    assert check_tree(build_docs(tmp_path)) == ()


def test_an_undocumented_top_level_directory_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "staging" / "README.md", "# Staging\n")

    assert any(
        "undocumented entry 'staging'" in message
        for message in messages(check_tree(docs))
    )


def test_a_missing_documented_top_level_file_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    (docs / "prd.md").unlink()

    assert any(
        "documented entry 'prd.md' is missing" in message
        for message in messages(check_tree(docs))
    )


def test_a_directory_without_a_readme_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    (docs / "hardware" / "README.md").unlink()

    problems = messages(check_tree(docs))

    assert any("docs/hardware: has no README.md" in message for message in problems)


def test_a_feature_without_one_of_its_six_files_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    (docs / "simulation" / "features" / "demo" / "file-trees.md").unlink()

    assert any(
        "has no file-trees.md" in message for message in messages(check_tree(docs))
    )


def test_a_feature_readme_with_an_undeclared_section_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    readme = docs / "simulation" / "features" / "demo" / "README.md"
    write(readme, readme.read_text(encoding="utf-8") + "\n## Notes\n\nx\n")

    assert any(
        "undeclared '## Notes' section" in message
        for message in messages(check_tree(docs))
    )


def test_a_feature_document_missing_a_section_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(
        docs / "simulation" / "features" / "demo" / "requirements.md",
        "# Requirements\n\n## Outcome\n\nx\n",
    )

    problems = messages(check_tree(docs))

    assert any("missing '## Acceptance'" in message for message in problems)


def test_an_epic_readme_without_its_exit_condition_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(
        docs / "policy" / "README.md",
        "# Policy\n\n## Read next\n\n- [x](../README.md)\n",
    )

    assert any(
        "needs '## Closes when'" in message for message in messages(check_tree(docs))
    )


def test_an_area_document_keeps_its_own_sections(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(
        docs / "hardware" / "architecture.md",
        "# Architecture\n\n## Chassis\n\nx\n\n## Power\n\nx\n",
    )
    link_all(docs)

    assert check_tree(docs) == ()


def test_an_adr_section_that_is_not_a_decision_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "simulation" / "ADR.md", "# Decisions\n\n## Background\n\nx\n")

    assert any("is not a decision" in message for message in messages(check_tree(docs)))


def test_adr_numbering_must_start_at_one_without_gaps(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "simulation" / "ADR.md", "# Decisions\n\n### 02. Second\n\nx\n")

    assert any("numbered from 01" in message for message in messages(check_tree(docs)))


def test_a_ledger_with_a_section_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(
        docs / "simulation" / "features" / "demo" / "todo.md",
        "# Todo\n\n## Open\n\nx\n",
    )

    problems = messages(check_tree(docs))

    assert any("a ledger has a '## Open' section" in message for message in problems)


def test_an_unreachable_document_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "simulation" / "orphan.md", "# Orphan\n")

    assert any(
        "is not reachable from docs/README.md" in message
        for message in messages(check_tree(docs))
    )


def test_a_document_over_the_hard_line_limit_fails(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "paper" / "long.md", "x\n" * (FAILURE_LINES + 1))

    assert any(
        f"the limit is {FAILURE_LINES}" in message
        for message in messages(check_tree(docs))
    )


def test_the_glossary_is_exempt_from_the_line_limit(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "glossary.md", "x\n" * (FAILURE_LINES + 1))

    assert check_tree(docs) == ()


def test_the_paper_draft_is_exempt_from_the_line_limit(tmp_path: Path) -> None:
    docs = build_docs(tmp_path)
    write(docs / "paper" / "paper.md", "x\n" * (FAILURE_LINES + 1))
    link_all(docs)

    assert check_tree(docs) == ()


def test_a_long_document_warns_without_failing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docs = build_docs(tmp_path)
    write(docs / "paper" / "long.md", "x\n" * (WARNING_LINES + 1))
    link_all(docs)

    assert main(["--docs-root", str(docs)]) == 0
    output = capsys.readouterr().out
    assert "WARNING" in output
    assert f"before {FAILURE_LINES}" in output


def test_a_broken_tree_exits_non_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docs = build_docs(tmp_path)
    (docs / "prd.md").unlink()
    link_all(docs)

    assert main(["--docs-root", str(docs)]) == 1
    assert (
        "ERROR: docs: documented entry 'prd.md' is missing" in capsys.readouterr().out
    )
