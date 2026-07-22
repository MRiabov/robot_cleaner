"""Fast tests for the static Genesis lifecycle boundary checker."""

from __future__ import annotations

from pathlib import Path

from scripts.development.check_genesis_lifecycle import (
    LIFECYCLE_OWNER,
    lifecycle_violations,
)


def _write(root: Path, relative_path: Path | str, source: str) -> None:
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _valid_repository(root: Path) -> None:
    _write(
        root,
        LIFECYCLE_OWNER,
        """from importlib import import_module

def own(module, scene):
    imported = import_module("genesis")
    imported.init()
    module.Scene()
    scene.build()
""",
    )
    _write(root, "tests/general/test_neutral.py", "def test_neutral(): pass\n")
    _write(
        root,
        "tests/environment_generation/test_scene.py",
        "def test_scene(): pass\n",
    )


def test_single_owned_lifecycle_and_neutral_general_test_pass(tmp_path: Path) -> None:
    _valid_repository(tmp_path)

    assert lifecycle_violations(tmp_path) == []


def test_duplicate_and_dynamic_build_access_are_rejected(tmp_path: Path) -> None:
    _valid_repository(tmp_path)
    _write(
        tmp_path,
        "tests/genesis/test_escape.py",
        "def test_escape(scene):\n    scene.build()\n    getattr(scene, 'build')()\n",
    )

    violations = lifecycle_violations(tmp_path)

    assert any("call 'build' must occur exactly once" in item for item in violations)
    assert any("dynamic Genesis lifecycle access" in item for item in violations)


def test_general_tests_reject_project_import_dynamic_import_and_marker(
    tmp_path: Path,
) -> None:
    _valid_repository(tmp_path)
    _write(
        tmp_path,
        "tests/general/test_leak.py",
        """from importlib import import_module
import pytest
from robot_cleaner.simulation.genesis import GenesisEnvironment

pytestmark = pytest.mark.genesis
module = import_module("genesis")
""",
    )

    violations = lifecycle_violations(tmp_path)

    assert sum("Genesis import forbidden" in item for item in violations) == 2
    assert any("Genesis marker forbidden" in item for item in violations)


def test_aliased_dynamic_imports_are_rejected(tmp_path: Path) -> None:
    _valid_repository(tmp_path)
    _write(
        tmp_path,
        "tests/general/test_aliases.py",
        """import importlib as loader
from importlib import import_module as load

first = loader.import_module("genesis")
second = load("genesis")
third = __import__("genesis")
""",
    )

    violations = lifecycle_violations(tmp_path)

    assert sum("Genesis import forbidden" in item for item in violations) == 3


def test_environment_generation_rejects_genesis_imports(tmp_path: Path) -> None:
    _valid_repository(tmp_path)
    _write(
        tmp_path,
        "tests/environment_generation/test_leak.py",
        "from robot_cleaner.simulation.genesis import GenesisEnvironment\n",
    )

    violations = lifecycle_violations(tmp_path)

    assert any("Genesis import forbidden" in item for item in violations)


def test_general_tests_reject_complete_residential_generator(tmp_path: Path) -> None:
    _valid_repository(tmp_path)
    _write(
        tmp_path,
        "tests/general/test_generator_leak.py",
        "from robot_cleaner.simulation.environment.residential.generation.site "
        "import ResidentialSceneGenerator\n",
    )

    violations = lifecycle_violations(tmp_path)

    assert any(
        "ResidentialSceneGenerator import forbidden" in item for item in violations
    )
