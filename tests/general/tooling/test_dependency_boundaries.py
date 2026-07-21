"""Static import boundaries for the layered robot-cleaner package."""

import ast
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[3]
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"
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


def test_layer_dependencies_point_inward() -> None:
    """Report every importer and imported layer that crosses its allowed boundary."""
    violations: list[str] = []
    for path in SOURCE_ROOT.rglob("*.py"):
        importer = path.relative_to(SOURCE_ROOT).parts[0]
        if importer not in LAYERS:
            continue
        for imported in _robot_cleaner_imports(path):
            parts = imported.split(".")
            if len(parts) < 2 or parts[1] not in LAYERS:
                continue
            imported_layer = parts[1]
            if imported_layer not in ALLOWED_LAYERS[importer]:
                violations.append(
                    f"{path.relative_to(REPOSITORY_ROOT)} imports {imported}"
                )
            elif (
                importer == "simulation"
                and imported_layer == "runtime"
                and not imported.startswith("robot_cleaner.runtime.ports")
            ):
                violations.append(
                    f"{path.relative_to(REPOSITORY_ROOT)} imports concrete {imported}"
                )
    assert violations == [], "invalid package dependencies:\n" + "\n".join(
        sorted(violations)
    )


def test_internal_imports_name_leaf_modules() -> None:
    """Disallow package-root symbol imports and implicit re-export contracts."""
    package_modules = {
        ".".join(path.parent.relative_to(REPOSITORY_ROOT / "src").parts)
        for path in SOURCE_ROOT.rglob("__init__.py")
    }
    violations = sorted(
        f"{path.relative_to(REPOSITORY_ROOT)} imports package {imported}"
        for path in SOURCE_ROOT.rglob("*.py")
        for imported in _robot_cleaner_imports(path)
        if imported in package_modules
    )
    assert violations == [], "non-leaf internal imports:\n" + "\n".join(violations)
