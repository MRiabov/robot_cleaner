"""Apply the move map's symbol renames through `rope`.

This is the one-off codemod of code restructure PR 11. It reads the
`symbol` rows that PR 6's map assigns to PR 11 and renames each definition to
the row's replacement, across `src/`, `tests/`, and `scripts/`. PR 12 deletes
this module with the rest of the rename track.

`rope` is used rather than a syntax-only rewrite because it resolves each
reference to its definition. Renaming `RuntimeController.environment` therefore
leaves `GenesisEnvironment.environment` alone, which is the whole reason the map
can carry several rows with the same attribute name.

The codemod is idempotent: a definition that already carries its replacement is
skipped, so re-running it on the merged tree reports no change. `check` is the
residual scan the plan requires: it reports every old name that still appears as
an identifier, which is a reference `rope` could not infer.

Standard library plus `rope`, like the other development scripts.
"""

from __future__ import annotations

import argparse
import ast
import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from rope.base.project import Project
from rope.refactor.rename import Rename

from scripts.development.checks.folder_structure.move_map import (
    applied_name_map,
    current_qualified_name,
    dotted_module,
    rename_entries,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MAP_PATH = (
    Path("scripts") / "development" / "checks" / "folder_structure" / "move-map.json"
)
CODEMOD_PULL_REQUEST = "PR 11"
STRUCTURAL_NODES = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Target:
    """One definition the map names, and the name it should carry."""

    source: str
    module: str
    scope: tuple[str, ...]
    old_name: str
    new_name: str

    @property
    def qualified_name(self) -> str:
        return ".".join((self.module, *self.scope, self.old_name))


@dataclass(frozen=True)
class Resolved:
    """One definition in a parsed module, with its offset in the source."""

    node: ast.AST
    name: str
    offset: int


def rename_targets(document: dict[str, object]) -> tuple[Target, ...]:
    """Return every symbol row this pull request applies, in rename order."""
    targets: list[Target] = []
    for raw in document.get("rows", []):
        if not isinstance(raw, dict):
            continue
        source = str(raw["source"])
        module = dotted_module(source)
        for rename in raw.get("renames") or []:
            if not isinstance(rename, dict):
                continue
            new = rename.get("new")
            if rename.get("applied_by") != CODEMOD_PULL_REQUEST or new is None:
                continue
            if rename.get("tag") != "symbol":
                continue
            qualified = str(rename["old"])
            scope = tuple(qualified.removeprefix(f"{module}.").split(".")[:-1])
            targets.append(
                Target(
                    source=source,
                    module=module,
                    scope=scope,
                    old_name=str(qualified).rsplit(".", 1)[-1],
                    new_name=str(new).rsplit(".", 1)[-1],
                )
            )
    # A member is renamed before the name that owns it, so the old qualified
    # name still resolves when its own turn comes.
    return tuple(
        sorted(targets, key=lambda item: (-len(item.scope), item.source, item.old_name))
    )


def _scope_nodes(node: ast.AST) -> Iterator[ast.AST]:
    """Yield the definitions a scope binds, without entering a nested scope."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, STRUCTURAL_NODES):
            yield child
        elif isinstance(child, ast.arg):
            yield child
        elif isinstance(child, ast.AnnAssign):
            if isinstance(child.target, ast.Name | ast.Attribute):
                yield child.target
        elif isinstance(child, ast.Assign):
            for target in child.targets:
                if isinstance(target, ast.Name | ast.Attribute):
                    yield target
        elif isinstance(child, ast.withitem) and child.optional_vars is not None:
            if isinstance(child.optional_vars, ast.Name | ast.Attribute):
                yield child.optional_vars
        elif isinstance(child, ast.stmt):
            # A local may be bound inside a branch, loop, or `try` block.
            yield from _scope_nodes(child)


def _defined_name(node: ast.AST) -> str | None:
    if isinstance(node, STRUCTURAL_NODES):
        return node.name
    if isinstance(node, ast.arg):
        return node.arg
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _name_offset(source: str, node: ast.AST) -> int:
    lines = source.splitlines(keepends=True)
    start = sum(len(line) for line in lines[: node.lineno - 1]) + node.col_offset
    name = _defined_name(node)
    if name is None:
        raise ValueError(f"{type(node).__name__} defines no name")
    if isinstance(node, STRUCTURAL_NODES):
        return source.index(name, start)
    if isinstance(node, ast.Attribute):
        return node.end_col_offset - len(node.attr)  # type: ignore[attr-defined]
    return start


def resolve(tree: ast.Module, target: Target) -> ast.AST | None:
    """Return the definition *target* names in *tree*, if it carries the old name."""
    scopes: list[ast.AST] = [tree]
    for segment in (*target.scope, target.old_name):
        matches = [
            node
            for scope in scopes
            for node in _scope_nodes(scope)
            if _defined_name(node) == segment
        ]
        if not matches:
            return None
        scopes = matches
    return scopes[0]


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def current_definition(path: Path, target: Target) -> Resolved | None:
    source = path.read_text(encoding="utf-8")
    node = resolve(ast.parse(source, filename=str(path)), target)
    if node is None:
        return None
    return Resolved(node, target.old_name, _name_offset(source, node))


def needs_rename(target: Target) -> bool:
    """Return whether *target* still carries its old name."""
    return current_definition(REPOSITORY_ROOT / target.source, target) is not None


def apply_target(
    project: Project, target: Target, renamed: dict[tuple[str, str], str]
) -> str:
    """Rename one definition through rope; return a status line."""
    path = REPOSITORY_ROOT / target.source
    current = current_definition(path, target)
    if current is None:
        replacement = Target(
            target.source,
            target.module,
            tuple(
                renamed.get((target.source, segment), segment)
                for segment in target.scope
            ),
            target.new_name,
            target.new_name,
        )
        if current_definition(path, replacement) is not None:
            return f"done  {target.qualified_name} -> {target.new_name}"
        raise LookupError(f"{target.qualified_name}: neither the old nor the new name")
    resource = project.get_resource(target.source)
    changes = Rename(project, resource, current.offset).get_changes(target.new_name)
    if not changes.get_changed_resources():
        return f"none  {target.qualified_name} -> {target.new_name}"
    project.do(changes)
    return f"apply {target.qualified_name} -> {target.new_name}"


def changed_files(before: dict[str, str]) -> list[str]:
    """Return the relative paths whose text differs from *before*."""
    return sorted(
        relative
        for relative, text in before.items()
        if (REPOSITORY_ROOT / relative).read_text(encoding="utf-8") != text
    )


def read_python_sources() -> dict[str, str]:
    """Return every governed Python file's text keyed by relative path."""
    sources: dict[str, str] = {}
    for root in ("src", "tests", "scripts"):
        for path in sorted((REPOSITORY_ROOT / root).rglob("*.py")):
            sources[path.relative_to(REPOSITORY_ROOT).as_posix()] = path.read_text(
                encoding="utf-8"
            )
    return sources


def residual_hits(document: dict[str, object]) -> list[str]:
    """Return every identifier still carrying a name this pull request renames.

    The scan follows what rope changed, not every use of the bare word. A
    function's local name is checked in its own body; a class member is checked
    in the files that import the class and in its module; a public top-level
    name is checked everywhere. A name that another row keeps stays legal, so a
    serialized field called `environment` does not make the renamed
    `RuntimeController.environment` invisible.
    """
    kept = _kept_qualified_names(document)
    applied = applied_name_map(document)
    parsed = {
        relative: ast.parse(text) for relative, text in read_python_sources().items()
    }
    occurrences = _occurrences(parsed)
    imports = _import_index(parsed)
    hits: list[str] = []
    seen: set[tuple[str, str]] = set()
    for target in rename_targets(document):
        current = current_qualified_name(
            target.module, target.scope, target.old_name, applied
        )
        if current in kept:
            continue
        kind, owner, definition = _current_kind_and_owner(target, applied)
        files = set(_reference_files(target, parsed, imports, kind, owner))
        if kind == DefinitionKind.FUNCTION and target.scope:
            candidates = ((target.source, node) for node in ast.walk(definition))
        else:
            candidates = (
                (relative, node)
                for relative, node in occurrences.get(target.old_name, ())
                if relative in files
            )
        for relative, node in candidates:
            if not _references(node, target, kind):
                continue
            key = (relative, target.old_name)
            if key in seen:
                continue
            seen.add(key)
            hits.append(f"{relative}:{node.lineno}: {target.old_name} still appears")
    return hits


def _occurrences(
    parsed: dict[str, ast.Module],
) -> dict[str, list[tuple[str, ast.AST]]]:
    """Index every reference the scan can report, once, by the name it carries."""
    occurrences: dict[str, list[tuple[str, ast.AST]]] = {}
    for relative, tree in parsed.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                occurrences.setdefault(node.id, []).append((relative, node))
            elif isinstance(node, ast.Attribute):
                occurrences.setdefault(node.attr, []).append((relative, node))
            elif isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if keyword.arg is not None:
                        occurrences.setdefault(keyword.arg, []).append((relative, node))
    return occurrences


class DefinitionKind(StrEnum):
    """What a renamed definition is, which decides how its references look."""

    CLASS = "class"
    FUNCTION = "function"
    VALUE = "value"


def _current_kind_and_owner(
    target: Target, applied: dict[tuple[str, tuple[str, ...], str], str]
) -> tuple[DefinitionKind, str, ast.AST]:
    """Return the post-rename kind and owning name of one target."""
    current = current_qualified_name(
        target.module, target.scope, target.old_name, applied
    )
    parts = current.removeprefix(f"{target.module}.").split(".")
    path = REPOSITORY_ROOT / target.source
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if not target.scope:
        node = resolve(
            tree, Target(target.source, target.module, (), parts[-1], parts[-1])
        )
        owner = parts[-1]
    else:
        scope = tuple(parts[:-1])
        node = resolve(
            tree, Target(target.source, target.module, scope[:-1], scope[-1], scope[-1])
        )
        owner = scope[0]
    match node:
        case ast.ClassDef():
            return DefinitionKind.CLASS, owner, node
        case ast.FunctionDef() | ast.AsyncFunctionDef():
            return DefinitionKind.FUNCTION, owner, node
        case _:
            return DefinitionKind.VALUE, owner, node


def _kept_qualified_names(document: dict[str, object]) -> frozenset[str]:
    """Return the names a row keeps, after PR 11's own renames are applied."""
    applied = applied_name_map(document)
    kept: set[str] = set()
    for module, scope, name, rename in rename_entries(document):
        if rename.get("applied_by") == CODEMOD_PULL_REQUEST:
            continue
        kept.add(current_qualified_name(module, scope, name, applied))
    return frozenset(kept)


def _references(node: ast.AST, target: Target, kind: DefinitionKind) -> bool:
    """Return whether *node* is a reference the map says *target* renames."""
    if kind == DefinitionKind.FUNCTION:
        return (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id == target.old_name
        )
    if isinstance(node, ast.Attribute):
        return node.attr == target.old_name
    if not target.scope and isinstance(node, ast.Name):
        return isinstance(node.ctx, ast.Load) and node.id == target.old_name
    if kind == DefinitionKind.CLASS and target.scope and isinstance(node, ast.Call):
        callee = ast.unparse(node.func).rsplit(".", 1)[-1]
        return callee == target.scope[0] and any(
            keyword.arg == target.old_name for keyword in node.keywords
        )
    return False


def _import_index(
    parsed: dict[str, ast.Module],
) -> dict[tuple[str, str], set[str]]:
    """Map each imported module tail and name to the files that import it."""
    imports: dict[tuple[str, str], set[str]] = {}
    for relative, tree in parsed.items():
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            tail = node.module.rsplit(".", 1)[-1]
            for alias in node.names:
                imports.setdefault((tail, alias.name), set()).add(relative)
    return imports


def _reference_files(
    target: Target,
    parsed: dict[str, ast.Module],
    imports: dict[tuple[str, str], set[str]],
    kind: DefinitionKind,
    owner: str,
) -> list[str]:
    """Return the files where *target*'s name is a reference worth scanning."""
    if not target.scope and not target.old_name.startswith("_"):
        return list(parsed)
    if target.scope and kind == DefinitionKind.FUNCTION:
        return [target.source]
    tail = target.module.rsplit(".", 1)[-1]
    return sorted({target.source, *imports.get((tail, owner), set())})


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--map", type=Path, default=REPOSITORY_ROOT / MAP_PATH, help="move map"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="report identifiers that still carry a renamed name",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print each rename without writing it",
    )
    arguments = parser.parse_args(argv)
    document = json.loads(arguments.map.read_text(encoding="utf-8"))
    targets = rename_targets(document)

    if arguments.check:
        hits = residual_hits(document)
        for hit in hits:
            print(hit)
        print(f"{len(hits)} residual identifier(s) for {len(targets)} rename(s)")
        return 1 if hits else 0

    before = read_python_sources()
    project = Project(str(REPOSITORY_ROOT), ropefolder=None)
    renamed = {(target.source, target.old_name): target.new_name for target in targets}
    try:
        for target in targets:
            if arguments.dry_run:
                current = current_definition(REPOSITORY_ROOT / target.source, target)
                status = "apply" if current else "done"
                print(f"{status} {target.qualified_name} -> {target.new_name}")
            else:
                print(apply_target(project, target, renamed))
    finally:
        project.close()

    if arguments.dry_run:
        return 0
    changed = changed_files(before)
    print(f"{len(targets)} rename(s) applied; {len(changed)} file(s) changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
