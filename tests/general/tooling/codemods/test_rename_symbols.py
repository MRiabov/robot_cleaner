"""The PR 11 symbol codemod resolves the map and leaves no old name behind."""

from __future__ import annotations

import json
from pathlib import Path

from rope.base.project import Project

from scripts.development.codemods.rename_symbols import (
    MAP_PATH,
    REPOSITORY_ROOT,
    Target,
    apply_target,
    current_definition,
    rename_targets,
    residual_hits,
)


def document() -> dict[str, object]:
    return json.loads((REPOSITORY_ROOT / MAP_PATH).read_text(encoding="utf-8"))


def test_the_map_names_one_replacement_per_symbol() -> None:
    targets = rename_targets(document())

    assert len(targets) == 57
    assert len({target.qualified_name for target in targets}) == len(targets)
    assert all(target.new_name != target.old_name for target in targets)


def test_a_member_resolves_before_the_class_that_owns_it() -> None:
    targets = rename_targets(document())
    nested = next(
        index
        for index, target in enumerate(targets)
        if target.scope and target.scope[0] == "VisualReviewRecord"
    )
    owner = next(
        index
        for index, target in enumerate(targets)
        if target.qualified_name.endswith(".VisualReviewRecord")
    )

    assert nested < owner


def test_current_definition_finds_a_class_member(tmp_path: Path) -> None:
    path = tmp_path / "module.py"
    path.write_text("class StoredRecordReference:\n    kind: str\n", encoding="utf-8")

    found = current_definition(
        path,
        Target(
            source="module.py",
            module="package.module",
            scope=("StoredRecordReference",),
            old_name="kind",
            new_name="record_kind",
        ),
    )

    assert found is not None
    assert found.name == "kind"


def test_the_merged_tree_needs_no_rename() -> None:
    targets = rename_targets(document())
    renamed = {(target.source, target.old_name): target.new_name for target in targets}
    project = Project(str(REPOSITORY_ROOT), ropefolder=None)
    try:
        statuses = [apply_target(project, target, renamed) for target in targets]
    finally:
        project.close()

    assert statuses == [
        f"done  {target.qualified_name} -> {target.new_name}" for target in targets
    ]


def test_no_symbol_rename_is_left_in_the_tree() -> None:
    assert residual_hits(document()) == []
