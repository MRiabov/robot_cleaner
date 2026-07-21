"""Static ownership rules for the Python, test, and script hierarchy."""

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[3]
ARCHITECTURE_ROOTS = frozenset(
    {
        "contracts",
        "scene",
        "evaluation",
        "policy",
        "runtime",
        "simulation",
        "orchestration",
    }
)
MILESTONE_NAME = re.compile(r"(?:^|_)(?:m|o|p)\d+_", re.IGNORECASE)


def test_architecture_roots_do_not_contain_implementation_modules() -> None:
    """Require every implementation module to have a named responsibility owner."""
    source_root = REPOSITORY_ROOT / "src" / "robot_cleaner"
    offenders = sorted(
        path.relative_to(REPOSITORY_ROOT).as_posix()
        for owner in ARCHITECTURE_ROOTS
        for path in (source_root / owner).glob("*.py")
        if path.name != "__init__.py"
    )
    assert offenders == [], f"loose architecture modules: {offenders}"


def test_python_filenames_do_not_encode_delivery_milestones() -> None:
    """Keep implementation paths stable when milestone ownership changes."""
    offenders = sorted(
        path.relative_to(REPOSITORY_ROOT).as_posix()
        for root_name in ("src", "scripts", "tests")
        for path in (REPOSITORY_ROOT / root_name).rglob("*.py")
        if MILESTONE_NAME.search(path.stem)
    )
    assert offenders == [], f"milestone-coded Python filenames: {offenders}"


def test_tests_are_nested_by_owner_without_changing_tier_roots() -> None:
    """Keep tier configuration shallow while requiring test ownership below it."""
    offenders = sorted(
        path.relative_to(REPOSITORY_ROOT).as_posix()
        for tier in ("general", "genesis", "rendering", "qualification")
        for path in (REPOSITORY_ROOT / "tests" / tier).glob("test_*.py")
    )
    assert offenders == [], f"tests without an owner package: {offenders}"
