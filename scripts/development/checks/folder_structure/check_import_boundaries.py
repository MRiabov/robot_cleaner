"""Static import rules for the layered robot-cleaner package.

Three rules, all read from the source tree:

- a feature imports only the layers beneath it, and a consumer reaches another
  epic through that epic's published models and contracts, never its
  `infrastructure/`;
- an internal import names a leaf module, never a package that re-exports;
- a third-party simulator API is imported only inside its backend, and only
  lazily, so a base install that has no simulator extra still imports every
  module.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"
SIMULATOR_BACKENDS = {
    "genesis": SOURCE_ROOT / "simulation" / "genesis",
    "mujoco": SOURCE_ROOT / "simulation" / "mujoco",
}
LAYERS = frozenset(
    {
        "shared",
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
    "shared": frozenset({"shared"}),
    "contracts": frozenset({"shared", "contracts", "policy"}),
    "scene": frozenset({"shared", "contracts", "scene"}),
    "evaluation": frozenset(
        {"shared", "contracts", "scene", "evaluation", "runtime", "simulation"}
    ),
    "policy": frozenset(
        {
            "shared",
            "contracts",
            "scene",
            "evaluation",
            "policy",
            "runtime",
            "simulation",
        }
    ),
    "runtime": frozenset({"shared", "contracts", "scene", "policy", "runtime"}),
    "simulation": frozenset(
        {
            "shared",
            "contracts",
            "scene",
            "evaluation",
            "policy",
            "simulation",
            "runtime",
        }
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
            elif importer in {"policy", "simulation"} and imported.startswith(
                "robot_cleaner.runtime.infrastructure"
            ):
                problems.append(
                    f"{relative_path} imports runtime infrastructure {imported}"
                )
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


def _names_api(name: object, backend: str) -> bool:
    """Whether a dotted import name resolves to the third-party *backend* API."""
    if not isinstance(name, str):
        return False
    return name == backend or name.startswith(f"{backend}.")


def _imports_api_at_module_scope(tree: ast.Module, backend: str) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Import) and any(
            _names_api(alias.name, backend) for alias in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and _names_api(node.module, backend):
            return True
    return False


def _imports_api(tree: ast.AST, backend: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
            _names_api(alias.name, backend) for alias in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and _names_api(node.module, backend):
            return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "import_module"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and _names_api(node.args[0].value, backend)
        ):
            return True
    return False


def _simulator_boundary_problems() -> list[str]:
    """Each backend is the only place its own third-party API may be imported."""
    problems: list[str] = []
    for path in sorted(SOURCE_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for backend, boundary in SIMULATOR_BACKENDS.items():
            if path.is_relative_to(boundary) or not _imports_api(tree, backend):
                continue
            problems.append(
                f"{path.relative_to(SOURCE_ROOT)} imports the {backend} API "
                f"outside {boundary.relative_to(REPOSITORY_ROOT).as_posix()}"
            )
    return problems


def _simulator_laziness_problems() -> list[str]:
    """A base install without a simulator extra still imports every module."""
    problems: list[str] = []
    for path in sorted(SOURCE_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for backend in SIMULATOR_BACKENDS:
            if _imports_api_at_module_scope(tree, backend):
                problems.append(
                    f"{path.relative_to(SOURCE_ROOT)} imports {backend} at "
                    "module scope; a base install has no sim extra"
                )
    return problems


def main() -> int:
    problems = (
        _layer_problems()
        + _leaf_import_problems()
        + _simulator_boundary_problems()
        + _simulator_laziness_problems()
    )
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
