"""Enforce the static Genesis lifecycle and general-test dependency boundaries."""

from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

LIFECYCLE_OWNER = Path("src/robot_cleaner/simulation/genesis/runtime/lifecycle.py")
GENESIS_SOURCE = Path("src/robot_cleaner/simulation/genesis")
GENERAL_TESTS = Path("tests/general")
ENVIRONMENT_GENERATION_TESTS = Path("tests/environment_generation")
GENESIS_TEST_ROOTS = (Path("tests/genesis"), Path("tests/rendering"))
OWNED_CALLS = frozenset({"init", "Scene", "build"})
FORBIDDEN_DYNAMIC_NAMES = OWNED_CALLS | {"destroy"}


def lifecycle_violations(repository_root: Path) -> list[str]:
    """Return deterministic violations beneath one repository root."""
    direct_calls: dict[str, list[tuple[Path, int]]] = {name: [] for name in OWNED_CALLS}
    violations: list[str] = []
    lifecycle_paths = tuple(
        _python_files(repository_root, (GENESIS_SOURCE, *GENESIS_TEST_ROOTS))
    )

    for relative_path in lifecycle_paths:
        tree = _parse(repository_root, relative_path, violations)
        if tree is None:
            continue
        import_functions, import_modules = _dynamic_import_aliases(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in OWNED_CALLS:
                    direct_calls[node.func.attr].append((relative_path, node.lineno))
            if _is_dynamic_lifecycle_escape(node):
                violations.append(
                    f"{relative_path}:{node.lineno}: dynamic Genesis lifecycle access"
                )
            if (
                _imports_genesis_dynamically(
                    node,
                    import_functions=import_functions,
                    import_modules=import_modules,
                )
                and relative_path != LIFECYCLE_OWNER
            ):
                violations.append(
                    f"{relative_path}:{node.lineno}: dynamic Genesis import outside lifecycle owner"
                )

    for name, locations in sorted(direct_calls.items()):
        expected = [(LIFECYCLE_OWNER, _owner_line(repository_root, name))]
        if locations != expected:
            formatted = ", ".join(f"{path}:{line}" for path, line in locations)
            violations.append(
                f"Genesis lifecycle call {name!r} must occur exactly once in "
                f"{LIFECYCLE_OWNER}; found [{formatted}]"
            )

    for relative_path in _python_files(
        repository_root, (GENERAL_TESTS, ENVIRONMENT_GENERATION_TESTS)
    ):
        tree = _parse(repository_root, relative_path, violations)
        if tree is None:
            continue
        import_functions, import_modules = _dynamic_import_aliases(tree)
        for node in ast.walk(tree):
            if _imports_project_or_third_party_genesis(
                node,
                import_functions=import_functions,
                import_modules=import_modules,
            ):
                violations.append(
                    f"{relative_path}:{node.lineno}: Genesis import forbidden in "
                    "simulator-neutral tests"
                )
            if _is_genesis_marker(node):
                violations.append(
                    f"{relative_path}:{node.lineno}: Genesis marker forbidden in general tests"
                )
            if relative_path.is_relative_to(
                GENERAL_TESTS
            ) and _imports_complete_generator(node):
                violations.append(
                    f"{relative_path}:{node.lineno}: ResidentialSceneGenerator import "
                    "forbidden in general tests"
                )

    return sorted(set(violations))


def _python_files(repository_root: Path, roots: Iterable[Path]) -> Iterable[Path]:
    for relative_root in roots:
        root = repository_root / relative_root
        if not root.exists():
            continue
        yield from sorted(
            path.relative_to(repository_root) for path in root.rglob("*.py")
        )


def _parse(
    repository_root: Path, relative_path: Path, violations: list[str]
) -> ast.AST | None:
    try:
        return ast.parse(
            (repository_root / relative_path).read_text(encoding="utf-8"),
            filename=str(relative_path),
        )
    except SyntaxError as error:
        violations.append(f"{relative_path}:{error.lineno or 0}: invalid Python syntax")
        return None


def _owner_line(repository_root: Path, attribute: str) -> int:
    tree = ast.parse((repository_root / LIFECYCLE_OWNER).read_text(encoding="utf-8"))
    matches = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == attribute
    ]
    return matches[0] if len(matches) == 1 else -1


def _is_dynamic_lifecycle_escape(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "getattr"
        and len(node.args) >= 2
        and isinstance(node.args[1], ast.Constant)
        and node.args[1].value in FORBIDDEN_DYNAMIC_NAMES
    )


def _dynamic_import_aliases(tree: ast.AST) -> tuple[set[str], set[str]]:
    import_functions = {"__import__"}
    import_modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "importlib":
            import_functions.update(
                alias.asname or alias.name
                for alias in node.names
                if alias.name == "import_module"
            )
        if isinstance(node, ast.Import):
            import_modules.update(
                alias.asname or alias.name
                for alias in node.names
                if alias.name == "importlib"
            )
    return import_functions, import_modules


def _imports_genesis_dynamically(
    node: ast.AST, *, import_functions: set[str], import_modules: set[str]
) -> bool:
    if not isinstance(node, ast.Call) or not node.args:
        return False
    direct = isinstance(node.func, ast.Name) and node.func.id in import_functions
    qualified = (
        isinstance(node.func, ast.Attribute)
        and node.func.attr == "import_module"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id in import_modules
    )
    return (
        (direct or qualified)
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "genesis"
    )


def _imports_project_or_third_party_genesis(
    node: ast.AST, *, import_functions: set[str], import_modules: set[str]
) -> bool:
    if isinstance(node, ast.Import):
        return any(_is_genesis_module(alias.name) for alias in node.names)
    if isinstance(node, ast.ImportFrom) and node.module is not None:
        return _is_genesis_module(node.module)
    return _imports_genesis_dynamically(
        node, import_functions=import_functions, import_modules=import_modules
    )


def _is_genesis_module(module: str) -> bool:
    return (
        module == "genesis"
        or module.startswith("genesis.")
        or module == "robot_cleaner.simulation.genesis"
        or module.startswith("robot_cleaner.simulation.genesis.")
    )


def _imports_complete_generator(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.startswith(
            "robot_cleaner.simulation.environment.residential.generation"
        )
        and any(alias.name == "ResidentialSceneGenerator" for alias in node.names)
    )


def _is_genesis_marker(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "genesis"
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "mark"
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "pytest"
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(argv or ())
    repository_root = Path(arguments[0] if arguments else ".").resolve()
    violations = lifecycle_violations(repository_root)
    if violations:
        print("Genesis lifecycle boundary violations:")
        for violation in violations:
            print(f"- {violation}")
        return 1
    counts = Counter({"init": 1, "Scene": 1, "build": 1})
    print(
        "Genesis lifecycle boundary: "
        f"init={counts['init']} scene={counts['Scene']} build={counts['build']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
