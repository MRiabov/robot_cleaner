"""The MuJoCo package holds the only simulator import and carries no MJCF."""

from __future__ import annotations

import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[4] / "src" / "robot_cleaner"
PACKAGE = SOURCE_ROOT / "simulation" / "mujoco"


def test_no_mjcf_or_xml_robot_description() -> None:
    assert PACKAGE.is_dir()
    assert not list(PACKAGE.rglob("*.xml"))
    assert not list(PACKAGE.rglob("*.mjcf"))
    urdf = SOURCE_ROOT / "simulation" / "hardware_definition" / "p0_robot.urdf"
    assert urdf.is_file()


def test_mujoco_is_imported_only_inside_the_package() -> None:
    offenders: list[str] = []
    for path in SOURCE_ROOT.rglob("*.py"):
        if path.is_relative_to(PACKAGE):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name == "mujoco" or alias.name.startswith("mujoco.")
                for alias in node.names
            ):
                offenders.append(str(path.relative_to(SOURCE_ROOT)))
            if isinstance(node, ast.ImportFrom) and (
                node.module == "mujoco" or (node.module or "").startswith("mujoco.")
            ):
                offenders.append(str(path.relative_to(SOURCE_ROOT)))
    assert offenders == []


def test_the_package_does_not_import_genesis() -> None:
    offenders: list[str] = []
    for path in PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            module = getattr(node, "module", None)
            names = [alias.name for alias in getattr(node, "names", ())]
            if module and "genesis" in module:
                offenders.append(path.name)
            if any("genesis" in name for name in names):
                offenders.append(path.name)
    assert offenders == []
