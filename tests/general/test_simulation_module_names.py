import re
from pathlib import Path

MILESTONE_CODED_MODULE = re.compile(r"(?:m|o|p|q)\d+(?:_.*)?\.py")


def test_simulation_modules_use_domain_language_not_milestone_codes() -> None:
    simulation_root = (
        Path(__file__).resolve().parents[2] / "src" / "robot_cleaner" / "simulation"
    )

    coded_modules = sorted(
        path.relative_to(simulation_root)
        for path in simulation_root.rglob("*.py")
        if MILESTONE_CODED_MODULE.fullmatch(path.name)
    )

    assert coded_modules == []


def test_genesis_modules_are_grouped_by_domain_package() -> None:
    genesis_root = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "robot_cleaner"
        / "simulation"
        / "genesis"
    )

    root_modules = sorted(path.name for path in genesis_root.glob("*.py"))

    assert root_modules == ["__init__.py"]
