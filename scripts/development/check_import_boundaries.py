"""Static import rules for the layered robot-cleaner package.

Three rules, all read from the source tree:

- a feature imports only the layers beneath it, and the simulation layer may
  reach runtime only through its ports;
- an internal import names a leaf module, never a package that re-exports;
- the third-party Genesis API is imported only inside the Genesis backend, and
  only lazily so a base install still imports every module.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"
GENESIS_BOUNDARY = SOURCE_ROOT / "simulation" / "genesis"
LAYERS = frozenset(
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
ALLOWED_LAYERS = {
    "contracts": frozenset({"contracts"}),
    "scene": frozenset({"contracts", "scene"}),
    "evaluation": frozenset({"contracts", "scene", "evaluation"}),
    "policy": frozenset({"contracts", "scene", "evaluation", "policy"}),
    "runtime": frozenset({"contracts", "scene", "runtime"}),
    "simulation": frozenset(
        {"contracts", "scene", "evaluation", "simulation", "runtime"}
    ),
    "orchestration": LAYERS,
}


def _robot_cleaner_imports(path: Path) -> tuple[str, ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
        elif isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
    return tuple(name for name in imports if name.startswith("robot_cleaner."))


def _layer_problems() -> list[str]:
    """Report every importer and imported layer that crosses its boundary."""
    problems: list[str] = []
    for path in SOURCE_ROOT.rglob("*.py"):
        importer = path.relative_to(SOURCE_ROOT).parts[0]
        if importer not in LAYERS:
            continue
        for imported in _robot_cleaner_imports(path):
            parts = imported.split(".")
            if len(parts) < 2 or parts[1] not in LAYERS:
                continue
            imported_layer = parts[1]
            relative_path = path.relative_to(REPOSITORY_ROOT)
            if imported_layer not in ALLOWED_LAYERS[importer]:
                problems.append(f"{relative_path} imports {imported}")
            elif (
                importer == "simulation"
                and imported_layer == "runtime"
                and not imported.startswith("robot_cleaner.runtime.ports")
            ):
                problems.append(f"{relative_path} imports concrete {imported}")
    return problems


def _leaf_import_problems() -> list[str]:
    """Disallow package-root symbol imports and implicit re-export contracts."""
    package_modules = {
        ".".join(path.parent.relative_to(REPOSITORY_ROOT / "src").parts)
        for path in SOURCE_ROOT.rglob("__init__.py")
    }
    return [
        f"{path.relative_to(REPOSITORY_ROOT)} imports package {imported}"
        for path in SOURCE_ROOT.rglob("*.py")
        for imported in _robot_cleaner_imports(path)
        if imported in package_modules
    ]


def _imports_third_party_genesis_at_module_scope(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Import) and any(
            alias.name == "genesis" or alias.name.startswith("genesis.")
            for alias in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            if node.module == "genesis" or node.module.startswith("genesis."):
                return True
    return False


def _imports_third_party_genesis(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
            alias.name == "genesis" or alias.name.startswith("genesis.")
            for alias in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            if node.module == "genesis" or node.module.startswith("genesis."):
                return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "import_module"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "genesis"
        ):
            return True
    return False


def _genesis_boundary_problems() -> list[str]:
    """Only the Genesis backend may import the third-party Genesis API."""
    return [
        f"{path.relative_to(SOURCE_ROOT)} imports the Genesis API outside "
        "src/robot_cleaner/simulation/genesis"
        for path in SOURCE_ROOT.rglob("*.py")
        if not path.is_relative_to(GENESIS_BOUNDARY)
        and _imports_third_party_genesis(ast.parse(path.read_text(encoding="utf-8")))
    ]


def _genesis_laziness_problems() -> list[str]:
    """A base install without the sim extra still imports every module."""
    return [
        f"{path.relative_to(SOURCE_ROOT)} imports Genesis at module scope; "
        "a base install has no sim extra"
        for path in SOURCE_ROOT.rglob("*.py")
        if _imports_third_party_genesis_at_module_scope(
            ast.parse(path.read_text(encoding="utf-8"))
        )
    ]


def main() -> int:
    problems = (
        _layer_problems()
        + _leaf_import_problems()
        + _genesis_boundary_problems()
        + _genesis_laziness_problems()
    )
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
