import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MILESTONE_CODED_MODULE = re.compile(r"(?:m|o|p|q)\d+(?:_.*)?\.py")


def test_simulation_modules_use_domain_language_not_milestone_codes() -> None:
    simulation_root = REPOSITORY_ROOT / "src" / "robot_cleaner" / "simulation"

    coded_modules = sorted(
        path.relative_to(simulation_root)
        for path in simulation_root.rglob("*.py")
        if MILESTONE_CODED_MODULE.fullmatch(path.name)
    )

    assert coded_modules == []


def test_genesis_modules_are_grouped_by_domain_package() -> None:
    genesis_root = REPOSITORY_ROOT / "src" / "robot_cleaner" / "simulation" / "genesis"

    assert genesis_root.is_dir()
    root_modules = sorted(path.name for path in genesis_root.glob("*.py"))

    assert root_modules == ["__init__.py"]
