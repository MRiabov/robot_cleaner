"""Failure modes of the move-map checker, on a small repository of its own."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts.development.checks.folder_structure.move_map import (
    SCHEMA_VERSION,
    RepositoryStructure,
    build_source_outline,
    check_document,
    main,
)

REPOSITORY_ROOT = Path(__file__).parents[4]
GLOSSARY = """# Glossary

## Don't say

| Don't say | Say |
| --- | --- |
| site | job site |
| state / state machine | workflow state |

## Proposed additions
"""
FILE_TREES = """# File trees

### Epics

| Epic | What it owns | Its `infrastructure/` | Its features |
| --- | --- | --- | --- |
| `simulation/` | scenes | backend | `scene/` (nested epic), `hardware-definition/` |
| `policy/` | targets | plumbing | `window-order`, `cleaning` |
| `shared/` | names | none | none |

`simulation/scene/features/` holds `terrain` and `house-structure`. A family that
fails the nesting test is a section.

### Next
"""
SOURCE = "src/robot_cleaner"
MODULE_DESTINATION = f"{SOURCE}/policy/features/cleaning/planner.py"
SPLIT_SOURCE = f"{SOURCE}/scene/mixed.py"


def row(source: str, module: str, **fields: object) -> dict[str, object]:
    return {
        "source": source,
        "module": module,
        "type": "move",
        "status": "proposed",
        "epic": "policy",
        "feature": "cleaning",
        "destination": None,
        "renames": [],
        **fields,
    }


@pytest.fixture
def scene_arrangement(tmp_path: Path) -> RepositoryStructure:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "glossary.md").write_text(GLOSSARY, encoding="utf-8")
    (tmp_path / "docs" / "general-architecture").mkdir()
    (tmp_path / "docs" / "general-architecture" / "file-trees.md").write_text(
        FILE_TREES, encoding="utf-8"
    )
    package = tmp_path / SOURCE
    (package / "policy").mkdir(parents=True)
    (package / "scene").mkdir()
    (package / "policy" / "planner.py").write_text(
        "def plan() -> None: ...\n", encoding="utf-8"
    )
    (package / "scene" / "mixed.py").write_text(
        "class Terrain: ...\n\n\nclass Roof: ...\n\n\ndef site_state() -> None: ...\n",
        encoding="utf-8",
    )
    return RepositoryStructure(tmp_path)


@pytest.fixture
def document() -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "owner_decisions": [],
        "tests": [],
        "rows": [
            row(
                f"{SOURCE}/policy/planner.py",
                "robot_cleaner.policy.planner",
                destination=MODULE_DESTINATION,
            ),
            row(
                SPLIT_SOURCE,
                "robot_cleaner.scene.mixed",
                type="split",
                epic="simulation",
                feature=None,
                symbols=[
                    {
                        "name": "Terrain",
                        "destination": (
                            f"{SOURCE}/simulation/scene/features/terrain/models.py"
                        ),
                    },
                    {
                        "name": "Roof",
                        "destination": (
                            f"{SOURCE}/simulation/scene/features/"
                            "house_structure/models.py"
                        ),
                    },
                ],
                leftovers=["site_state"],
                renames=[
                    {
                        "old": "robot_cleaner.scene.mixed.site_state",
                        "new": None,
                        "tag": "symbol",
                        "keep": "compound",
                    }
                ],
            ),
        ],
    }


def rows_of(document: dict[str, object]) -> list[dict[str, object]]:
    rows = document["rows"]
    assert isinstance(rows, list)
    return rows


def test_a_total_injective_map_passes(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    assert check_document(document, scene_arrangement) == []


def test_missing_module_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    extra = scene_arrangement.source_root / "policy" / "orphan.py"
    extra.write_text("", encoding="utf-8")

    violations = check_document(document, scene_arrangement)

    assert f"{SOURCE}/policy/orphan.py: module is missing from the map" in violations


def test_module_listed_twice_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document).insert(1, deepcopy(rows_of(document)[0]))

    violations = check_document(document, scene_arrangement)

    assert f"{SOURCE}/policy/planner.py: module appears 2 times" in violations


def test_duplicate_destination_names_both_sources(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    second = scene_arrangement.source_root / "policy" / "second.py"
    second.write_text("", encoding="utf-8")
    rows_of(document).insert(
        1,
        row(
            f"{SOURCE}/policy/second.py",
            "robot_cleaner.policy.second",
            destination=MODULE_DESTINATION,
        ),
    )

    violations = check_document(document, scene_arrangement)

    assert (
        f"duplicate destination {MODULE_DESTINATION}: {SOURCE}/policy/planner.py, "
        f"{SOURCE}/policy/second.py"
    ) in violations


def test_two_symbols_with_one_path_and_name_are_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    extra = scene_arrangement.source_root / "scene" / "other.py"
    extra.write_text("class Terrain: ...\n", encoding="utf-8")
    target = f"{SOURCE}/simulation/scene/features/terrain/models.py"
    rows_of(document).insert(
        1,
        row(
            f"{SOURCE}/scene/other.py",
            "robot_cleaner.scene.other",
            type="split",
            symbols=[{"name": "Terrain", "destination": target}],
        ),
    )

    violations = check_document(document, scene_arrangement)

    assert any(
        item.startswith(f"duplicate symbol {target}::Terrain") for item in violations
    )


def test_stale_symbol_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document)[1]["leftovers"] = ["site_state", "gone"]

    violations = check_document(document, scene_arrangement)

    assert (
        f"{SPLIT_SOURCE}: stale symbol gone is not defined at the source" in violations
    )


def test_unassigned_top_level_definition_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document)[1]["leftovers"] = []

    violations = check_document(document, scene_arrangement)

    assert (
        f"{SPLIT_SOURCE}: site_state is in neither symbols nor leftovers" in violations
    )


@pytest.mark.parametrize(
    ("path", "segment"),
    [
        ("policy/features/cleaning/site/planner.py", "site"),
        ("policy/features/cleaning/state.py", "state.py"),
        ("policy/features/cleaning/state_machine.py", "state_machine.py"),
    ],
)
def test_banned_path_segment_is_reported(
    scene_arrangement: RepositoryStructure,
    document: dict[str, object],
    path: str,
    segment: str,
) -> None:
    destination = f"{SOURCE}/{path}"
    rows_of(document)[0]["destination"] = destination

    violations = check_document(document, scene_arrangement)

    assert (
        f"{rows_of(document)[0]['source']}: destination {destination} has banned segment {segment}"
        in violations
    )


def test_compound_segment_is_not_a_banned_segment(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document)[0]["destination"] = (
        f"{SOURCE}/policy/features/cleaning/job_site_planner.py"
    )

    assert check_document(document, scene_arrangement) == []


@pytest.mark.parametrize(
    "path",
    [
        "planner.py",
        "orchestration/planner.py",
        "policy/planner/planner.py",
        "policy/features/planner.py",
        "policy/features/unknown/planner.py",
        "simulation/scene/features/unknown/planner.py",
    ],
)
def test_destination_outside_the_documented_tree_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object], path: str
) -> None:
    rows_of(document)[0]["destination"] = f"{SOURCE}/{path}"

    assert any(
        "outside the documented tree" in item or "names no feature" in item
        for item in check_document(document, scene_arrangement)
    )


def test_move_with_no_epic_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document)[0]["epic"] = None

    violations = check_document(document, scene_arrangement)

    assert f"{SOURCE}/policy/planner.py: names no documented epic" in violations


def test_drift_name_with_no_row_is_reported(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rows_of(document)[1]["renames"] = []

    violations = check_document(document, scene_arrangement)

    assert (
        "robot_cleaner.scene.mixed.site_state: drift name has no rename row"
        in violations
    )


def test_rename_row_needs_a_replacement_or_a_keep(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    rename = rows_of(document)[1]["renames"]
    assert isinstance(rename, list)
    rename[0]["keep"] = None

    assert any(
        "neither a replacement nor a keep" in item
        for item in check_document(document, scene_arrangement)
    )


def test_blocked_row_keeps_every_candidate_injective(
    scene_arrangement: RepositoryStructure, document: dict[str, object]
) -> None:
    second = scene_arrangement.source_root / "policy" / "second.py"
    second.write_text("", encoding="utf-8")
    candidate = f"{SOURCE}/policy/features/window_order/models.py"
    decision = [{"id": "feature-name", "question": "which", "options": ["a", "b"]}]
    document["owner_decisions"] = decision
    rows_of(document)[0].update(
        destination=None,
        status="blocked",
        blocked_by="feature-name",
        candidates=[candidate, f"{SOURCE}/policy/features/job_sequencing/models.py"],
    )
    rows_of(document).insert(
        1,
        row(
            f"{SOURCE}/policy/second.py",
            "robot_cleaner.policy.second",
            status="blocked",
            blocked_by="feature-name",
            candidates=[candidate, f"{SOURCE}/policy/features/job_sequencing/other.py"],
        ),
    )

    violations = check_document(document, scene_arrangement)

    assert any(
        item.startswith(f"duplicate destination {candidate}") for item in violations
    )


def test_build_is_byte_identical_across_runs(
    scene_arrangement: RepositoryStructure,
) -> None:
    first = json.dumps(build_source_outline(scene_arrangement), sort_keys=True)

    assert first == json.dumps(build_source_outline(scene_arrangement), sort_keys=True)
    assert '"source": "src/robot_cleaner/scene/mixed.py"' in first


def test_check_exits_non_zero_and_lists_each_violation(
    scene_arrangement: RepositoryStructure,
    document: dict[str, object],
    capsys: pytest.CaptureFixture[str],
) -> None:
    rows_of(document).pop()
    map_path = scene_arrangement.root / "move-map.json"
    map_path.write_text(json.dumps(document), encoding="utf-8")

    status = main(
        ["--root", str(scene_arrangement.root), "check", "--map", str(map_path)]
    )

    assert status == 1
    output = capsys.readouterr().out
    assert f"{SPLIT_SOURCE}: module is missing from the map" in output
    assert (
        "robot_cleaner.scene.mixed.site_state: drift name has no rename row" in output
    )


def test_the_checked_in_map_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(REPOSITORY_ROOT), "check"]) == 0, capsys.readouterr().out
