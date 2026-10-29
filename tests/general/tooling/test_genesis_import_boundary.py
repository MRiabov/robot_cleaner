"""Static enforcement for the production Genesis API boundary."""

import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).parents[3] / "src" / "robot_cleaner"
GENESIS_BOUNDARY = SOURCE_ROOT / "simulation" / "genesis"


def test_third_party_genesis_api_exists_only_inside_genesis_boundary() -> None:
    """Production modules outside the adapter package cannot import Genesis APIs."""
    violations: list[str] = []
    for path in SOURCE_ROOT.rglob("*.py"):
        if path.is_relative_to(GENESIS_BOUNDARY):
            continue
        if _imports_third_party_genesis(ast.parse(path.read_text(encoding="utf-8"))):
            violations.append(str(path.relative_to(SOURCE_ROOT)))

    assert violations == []


def test_third_party_genesis_imports_are_lazy() -> None:
    """A base install without the ``sim`` extra still imports every module."""
    violations = [
        str(path.relative_to(SOURCE_ROOT))
        for path in SOURCE_ROOT.rglob("*.py")
        if _imports_third_party_genesis_at_module_scope(
            ast.parse(path.read_text(encoding="utf-8"))
        )
    ]

    assert violations == [], (
        "module-scope Genesis imports require the sim extra:\n" + "\n".join(violations)
    )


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
