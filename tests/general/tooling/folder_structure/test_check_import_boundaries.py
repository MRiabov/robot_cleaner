"""Failure modes of the feature import rules, on a small repository of its own."""

from pathlib import Path

import pytest

from scripts.development.checks.folder_structure.check_import_boundaries import (
    RepositoryStructure,
    _feature_problems,
    _package_import_problems,
)

SOURCE = "src/robot_cleaner"


def write(root: Path, relative: str, text: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def feature(root: Path, epic: str, name: str, import_line: str) -> None:
    write(root, f"{SOURCE}/{epic}/features/{name}/__init__.py")
    write(root, f"{SOURCE}/{epic}/features/{name}/module.py", import_line + "\n")


def readme(root: Path, epic: str, name: str, consumes: str = "") -> None:
    write(
        root,
        f"docs/{epic}/features/{name}/README.md",
        f"# {name}\n\n## Consumes\n\n{consumes}\n\n## Owns\n",
    )


@pytest.fixture
def scene_arrangement(tmp_path: Path) -> RepositoryStructure:
    feature(
        tmp_path,
        "policy",
        "a_one",
        "from robot_cleaner.runtime.features.b_one.models import Thing",
    )
    write(tmp_path, f"{SOURCE}/runtime/features/b_one/__init__.py")
    write(tmp_path, f"{SOURCE}/runtime/features/b_one/models.py", "class Thing: ...\n")
    write(tmp_path, f"{SOURCE}/policy/infrastructure/plumbing.py")
    write(tmp_path, f"{SOURCE}/runtime/infrastructure/backend.py")
    readme(tmp_path, "policy", "a-one")
    readme(tmp_path, "runtime", "b-one")
    return RepositoryStructure(tmp_path)


def test_undeclared_cross_epic_feature_import_is_reported(
    scene_arrangement: RepositoryStructure,
) -> None:
    problems = _feature_problems(scene_arrangement)

    assert len(problems) == 1
    assert "imports undeclared runtime feature" in problems[0]


def test_declared_cross_epic_feature_import_passes(
    scene_arrangement: RepositoryStructure,
) -> None:
    readme(
        scene_arrangement.root,
        "policy",
        "a-one",
        "`Thing` from [b one](../../../runtime/features/b-one/data-models.md).",
    )

    assert _feature_problems(scene_arrangement) == []


def test_another_epics_infrastructure_is_never_importable(
    scene_arrangement: RepositoryStructure,
) -> None:
    feature(
        scene_arrangement.root,
        "policy",
        "a_one",
        "from robot_cleaner.runtime.infrastructure.backend import Backend",
    )
    readme(
        scene_arrangement.root,
        "policy",
        "a-one",
        "`Thing` and `Backend` from the runtime epic.",
    )

    problems = _feature_problems(scene_arrangement)

    assert len(problems) == 1
    assert "imports runtime infrastructure" in problems[0]


def test_own_epic_infrastructure_and_siblings_are_allowed(
    scene_arrangement: RepositoryStructure,
) -> None:
    feature(
        scene_arrangement.root,
        "policy",
        "a_one",
        "from robot_cleaner.policy.infrastructure.plumbing import Pipe\n"
        "from robot_cleaner.policy.features.c_two.models import Other",
    )
    write(scene_arrangement.root, f"{SOURCE}/policy/features/c_two/__init__.py")
    write(
        scene_arrangement.root,
        f"{SOURCE}/policy/features/c_two/models.py",
        "class Other: ...\n",
    )

    assert _feature_problems(scene_arrangement) == []


def test_package_root_import_is_still_reported(
    scene_arrangement: RepositoryStructure,
) -> None:
    feature(
        scene_arrangement.root,
        "policy",
        "a_one",
        "from robot_cleaner.runtime.features.b_one import Thing",
    )

    problems = _package_import_problems(scene_arrangement)

    assert any("imports package" in problem for problem in problems)


def test_internal_backend_import_outside_the_package_is_reported() -> None:
    from scripts.development.checks.folder_structure.check_import_boundaries import (
        _internal_backend_problems,
    )

    scene_arrangement = RepositoryStructure(Path(__file__).resolve().parents[4])
    problems = _internal_backend_problems(scene_arrangement)
    assert all("outside its package" in problem for problem in problems)
    assert not any("mujoco" in problem for problem in problems)
