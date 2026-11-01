"""Build and check the code-restructure move map.

``build`` prints an outline of ``src/robot_cleaner`` from ``ast``: every module,
its top-level definitions, its line count, and its intra-package imports.
``check`` validates ``move-map.json`` and exits non-zero with every violation.

The script parses source and never imports the package, and it reads the
``## Don't say`` table straight from ``docs/glossary.md``.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TextIO

SCHEMA_VERSION = 1
PACKAGE = "robot_cleaner"
SOURCE_ROOT = Path("src") / PACKAGE
MAP_PATH = (
    Path("scripts") / "development" / "checks" / "folder_structure" / "move-map.json"
)
GLOSSARY_PATH = Path("docs") / "glossary.md"
FILE_TREES_PATH = Path("docs") / "general-architecture" / "file-trees.md"
GENESIS_PREFIX = f"{SOURCE_ROOT.as_posix()}/simulation/genesis/"
GENESIS_KEEP_REASON = "Genesis frozen until MJ-5 deletes it"

# The plan's PR 10 places the composition roots outside every epic.
COMPOSITION_ROOTS = frozenset({"cli", "scenarios"})
NESTED_EPIC = "simulation/scene"
DATA_MODEL_BASES = frozenset({"BaseModel"})
ENUM_BASES = frozenset({"Enum", "IntEnum", "StrEnum"})
IDENTIFIER_SEGMENT = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
BACKTICKED = re.compile(r"`([^`]+)`")
PATH_TERM = re.compile(r"[a-z0-9_]+")


class RowType(StrEnum):
    """What happens to one source module."""

    MOVE = "move"
    SPLIT = "split"
    KEEP = "keep"
    DELETE = "delete"


class RowStatus(StrEnum):
    """How settled one row is."""

    DECIDED = "decided"
    PROPOSED = "proposed"
    BLOCKED = "blocked"


class RenameTag(StrEnum):
    """Which later PR applies one rename, using the plan's four tags."""

    PATH = "path"
    SYMBOL = "symbol"
    SERIALIZED = "serialized"
    MANUAL = "manual"


@dataclass(frozen=True)
class Definition:
    """One defined name found by the drift scan."""

    qualified_name: str
    name: str
    is_serialized: bool


@dataclass
class ModuleFacts:
    """What ``ast`` says about one module."""

    path: str
    module: str
    line_count: int
    top_level: list[str]
    classes: list[str]
    functions: list[str]
    constants: list[str]
    imports: list[str]


@dataclass(frozen=True)
class RepositoryStructure:
    """The paths one check reads, so tests can point it at a small repository."""

    root: Path

    @property
    def source_root(self) -> Path:
        return self.root / SOURCE_ROOT

    @property
    def glossary(self) -> Path:
        return self.root / GLOSSARY_PATH

    @property
    def file_trees(self) -> Path:
        return self.root / FILE_TREES_PATH

    def python_files(self) -> list[Path]:
        return sorted(self.source_root.rglob("*.py"))

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


@dataclass(frozen=True)
class Tree:
    """The destinations the file trees allow."""

    epics: frozenset[str]
    nested_epics: frozenset[str]
    prefixes: frozenset[str]
    feature_parents: frozenset[str]


@dataclass(frozen=True)
class Symbol:
    """One symbol of a split row."""

    name: str
    destination: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True)
class Row:
    """One parsed row of the map."""

    source: str
    type: str
    status: str
    epic: str | None
    feature: str | None
    destination: str | None
    candidates: tuple[str, ...]
    blocked_by: str | None
    symbols: tuple[Symbol, ...]
    leftovers: tuple[str, ...]
    reason: str | None
    deleted_by: str | None


@dataclass
class Violations:
    """Every problem one check found; a check reports all of them, not the first."""

    messages: list[str] = field(default_factory=list)

    def add(self, message: str) -> None:
        self.messages.append(message)


def dotted_module(path: str) -> str:
    """Return the dotted module of a repository-relative source path."""
    parts = Path(path).with_suffix("").parts[1:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def segment_words(name: str) -> list[str]:
    """Split a snake or camel name into lower-case segments."""
    return [word.lower() for word in IDENTIFIER_SEGMENT.findall(name)]


def banned_terms(glossary_text: str) -> frozenset[str]:
    """Read the ``## Don't say`` table into lower-case, underscore-joined terms."""
    terms: set[str] = set()
    in_section = False
    for line in glossary_text.splitlines():
        if line.startswith("## "):
            in_section = line.strip() == "## Don't say"
            continue
        if not in_section or not line.startswith("|"):
            continue
        cell = line.split("|")[1].strip()
        if cell in {"Don't say", "---"}:
            continue
        plain = re.split(r"\s*/\s*|\s*,\s*", BACKTICKED.sub("", cell))
        for entry in [*BACKTICKED.findall(cell), *plain]:
            term = re.sub(r"[\s-]+", "_", entry.strip().lower())
            if PATH_TERM.fullmatch(term):
                terms.add(term)
    return frozenset(terms)


def banned_segment(segment: str, terms: frozenset[str]) -> bool:
    """Return whether one path segment is itself a banned term."""
    return Path(segment).stem.lower().replace("-", "_") in terms


def parse_source(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def base_names(node: ast.ClassDef) -> list[str]:
    names: list[str] = []
    for base in node.bases:
        match base:
            case ast.Name(id=name):
                names.append(name)
            case ast.Attribute(attr=name):
                names.append(name)
            case ast.Subscript(value=ast.Name(id=name)):
                names.append(name)
    return names


def class_bases(trees: Iterable[ast.Module]) -> dict[str, list[str]]:
    """Map every class name in the package to the bases it names."""
    bases: dict[str, list[str]] = defaultdict(list)
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases[node.name].extend(base_names(node))
    return bases


def descends_from(
    name: str, roots: frozenset[str], bases: dict[str, list[str]]
) -> bool:
    seen: set[str] = set()
    pending = [name]
    while pending:
        current = pending.pop()
        if current in roots:
            return True
        if current not in seen:
            seen.add(current)
            pending.extend(bases.get(current, []))
    return False


def assigned_names(target: ast.expr) -> Iterator[str]:
    match target:
        case ast.Name(id=name):
            yield name
        case ast.Tuple(elts=elements):
            for element in elements:
                yield from assigned_names(element)


def scan_definitions(
    node: ast.AST,
    prefix: str,
    bases: dict[str, list[str]],
    serialized_scope: bool = False,
) -> Iterator[Definition]:
    """Yield classes, functions, and annotated assignments with qualified names.

    Enum members are plain assignments, so they join the scan; they are the
    serialized values PR 12 owns.
    """
    for child in ast.iter_child_nodes(node):
        match child:
            case ast.ClassDef(name=name):
                qualified = f"{prefix}.{name}"
                yield Definition(qualified, name, False)
                is_data_model = descends_from(name, DATA_MODEL_BASES, bases)
                is_enum = descends_from(name, ENUM_BASES, bases)
                yield from scan_definitions(
                    child, qualified, bases, is_data_model or is_enum
                )
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name):
                qualified = f"{prefix}.{name}"
                yield Definition(qualified, name, False)
                yield from scan_definitions(child, qualified, bases)
            case ast.AnnAssign(target=ast.Name(id=name)):
                yield Definition(f"{prefix}.{name}", name, serialized_scope)
            case ast.AnnAssign(target=ast.Attribute(attr=name)):
                yield Definition(f"{prefix}.{name}", name, False)
            case ast.Assign(targets=targets) if (
                serialized_scope
                and isinstance(node, ast.ClassDef)
                and descends_from(node.name, ENUM_BASES, bases)
            ):
                for target in targets:
                    for name in assigned_names(target):
                        yield Definition(f"{prefix}.{name}", name, True)
            case _:
                yield from scan_definitions(child, prefix, bases, serialized_scope)


def is_drift_name(name: str, terms: frozenset[str]) -> bool:
    """Apply the Measured drift rule: one name segment is a banned term."""
    segments = segment_words(name)
    joined = "_".join(segments)
    return any(segment in terms for segment in segments) or any(
        "_" in term and f"_{term}_" in f"_{joined}_" for term in terms
    )


def is_whole_name_ban(name: str, terms: frozenset[str]) -> bool:
    """Apply the glossary's rule: the whole name is a banned term."""
    return "_".join(segment_words(name)) in terms


def drift_definitions(
    scene_arrangement: RepositoryStructure, terms: frozenset[str]
) -> dict[str, Definition]:
    """Return every defined name the Measured drift scan reports, by qualified name."""
    paths = scene_arrangement.python_files()
    trees = {path: parse_source(path) for path in paths}
    bases = class_bases(trees.values())
    found: dict[str, Definition] = {}
    for path, tree in trees.items():
        module = dotted_module(scene_arrangement.relative(path))
        for definition in scan_definitions(tree, module, bases):
            if is_drift_name(definition.name, terms):
                found[definition.qualified_name] = definition
    return found


def resolve_import(path: str, module: str | None, level: int) -> str | None:
    """Return the absolute dotted module of an import, or ``None`` if external."""
    if level == 0:
        return module if module and module.split(".")[0] == PACKAGE else None
    package = list(Path(path).parts[1:-1])
    anchor = package[: len(package) - level + 1]
    return ".".join([*anchor, *([module] if module else [])])


def import_edges(path: str, tree: ast.Module) -> Iterator[tuple[str, str]]:
    """Yield ``(module, name)`` for each intra-package import, however nested."""
    for node in ast.walk(tree):
        match node:
            case ast.Import(names=names):
                for alias in names:
                    if alias.name.split(".")[0] == PACKAGE:
                        yield alias.name, ""
            case ast.ImportFrom(module=module, level=level, names=names):
                resolved = resolve_import(path, module, level)
                if resolved is not None:
                    for alias in names:
                        yield resolved, alias.name


def top_level_names(tree: ast.Module) -> list[str]:
    """Return every top-level definition a split must account for."""
    names: list[str] = []
    for node in tree.body:
        match node:
            case ast.ClassDef(name=name):
                names.append(name)
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name):
                names.append(name)
            case ast.Assign(targets=targets):
                for target in targets:
                    names.extend(
                        name for name in assigned_names(target) if name != "__all__"
                    )
            case ast.AnnAssign(target=ast.Name(id=name)):
                names.append(name)
    return names


def module_facts(scene_arrangement: RepositoryStructure, path: Path) -> ModuleFacts:
    relative = scene_arrangement.relative(path)
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
    functions = [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    defined = top_level_names(tree)
    constants = [
        name for name in defined if name not in classes and name not in functions
    ]
    imports = sorted(
        {
            f"{module}.{name}" if name else module
            for module, name in import_edges(relative, tree)
        }
    )
    return ModuleFacts(
        path=relative,
        module=dotted_module(relative),
        line_count=len(text.splitlines()),
        top_level=defined,
        classes=classes,
        functions=functions,
        constants=constants,
        imports=imports,
    )


def build_source_outline(scene_arrangement: RepositoryStructure) -> dict[str, object]:
    """Return the outline ``build`` prints, sorted so reruns are byte-identical."""
    modules = [
        module_facts(scene_arrangement, path)
        for path in scene_arrangement.python_files()
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "modules": [
            {
                "source": facts.path,
                "module": facts.module,
                "line_count": facts.line_count,
                "classes": facts.classes,
                "functions": facts.functions,
                "constants": facts.constants,
                "imports": facts.imports,
            }
            for facts in modules
        ],
    }


def file_trees(text: str) -> Tree:
    """Parse the epics table and the nested epic's features from the file trees."""
    section = text.split("### Epics", 1)[1].split("###", 1)[0]
    epics: set[str] = set()
    prefixes: set[str] = set()
    feature_parents: set[str] = set()
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 6 or not cells[1].startswith("`"):
            continue
        epic = cells[1].strip("`").rstrip("/")
        epics.add(epic)
        if cells[3] == "none":
            prefixes.add(f"{epic}/")
            continue
        prefixes.add(f"{epic}/infrastructure/")
        for name in BACKTICKED.findall(cells[4]):
            feature = name.rstrip("/").replace("-", "_")
            if name.endswith("/") and feature == "hardware_definition":
                prefixes.add(f"{epic}/{feature}/")
            elif not name.endswith("/"):
                prefixes.add(f"{epic}/features/{feature}/")
                feature_parents.add(f"{epic}/features/")
    nested = re.search(
        r"`simulation/scene/features/` holds (.+?)\. A family", text, re.DOTALL
    )
    if nested is None:
        raise ValueError("the file trees no longer list the scene features")
    prefixes.add(f"{NESTED_EPIC}/infrastructure/")
    for name in BACKTICKED.findall(nested.group(1)):
        prefixes.add(f"{NESTED_EPIC}/features/{name.replace('-', '_')}/")
    feature_parents.add(f"{NESTED_EPIC}/features/")
    return Tree(
        epics=frozenset(epics),
        nested_epics=frozenset({NESTED_EPIC}),
        prefixes=frozenset(prefixes),
        feature_parents=frozenset(feature_parents),
    )


def parse_symbol(raw: dict[str, object]) -> Symbol:
    return Symbol(
        name=str(raw["name"]),
        destination=_optional(raw.get("destination")),
        candidates=tuple(str(item) for item in _sequence(raw.get("candidates"))),
    )


def _optional(value: object) -> str | None:
    return None if value is None else str(value)


def _sequence(value: object) -> list[object]:
    return list(value) if isinstance(value, list) else []


def parse_row(raw: dict[str, object]) -> Row:
    return Row(
        source=str(raw["source"]),
        type=str(raw["type"]),
        status=str(raw["status"]),
        epic=_optional(raw.get("epic")),
        feature=_optional(raw.get("feature")),
        destination=_optional(raw.get("destination")),
        candidates=tuple(str(item) for item in _sequence(raw.get("candidates"))),
        blocked_by=_optional(raw.get("blocked_by")),
        symbols=tuple(
            parse_symbol(item)
            for item in _sequence(raw.get("symbols"))
            if isinstance(item, dict)
        ),
        leftovers=tuple(str(item) for item in _sequence(raw.get("leftovers"))),
        reason=_optional(raw.get("reason")),
        deleted_by=_optional(raw.get("deleted_by")),
    )


def package_suffix(destination: str) -> str | None:
    prefix = f"{SOURCE_ROOT.as_posix()}/"
    return destination.removeprefix(prefix) if destination.startswith(prefix) else None


def check_destination(
    owner: str, destination: str, tree: Tree, terms: frozenset[str], out: Violations
) -> None:
    """Hold one chosen destination to the tree and to the Don't say table."""
    suffix = package_suffix(destination)
    if suffix is None:
        out.add(f"{owner}: destination {destination} is outside {SOURCE_ROOT}")
        return
    root = suffix.split("/", 1)[0]
    if root not in COMPOSITION_ROOTS and not _in_tree(suffix, tree):
        out.add(f"{owner}: destination {destination} is outside the documented tree")
    for parent in tree.feature_parents:
        if suffix.startswith(parent) and suffix.count("/") == parent.count("/"):
            out.add(f"{owner}: destination {destination} names no feature")
    for segment in Path(suffix).parts:
        if banned_segment(segment, terms):
            out.add(f"{owner}: destination {destination} has banned segment {segment}")


def _in_tree(suffix: str, tree: Tree) -> bool:
    if any(suffix.startswith(prefix) for prefix in tree.prefixes):
        return True
    parent = suffix.rpartition("/")[0]
    if parent in tree.epics | tree.nested_epics:
        return True
    return suffix.endswith("/__init__.py") and any(
        prefix.startswith(f"{parent}/") for prefix in tree.prefixes
    )


def check_row_fields(row: Row, tree: Tree, out: Violations) -> None:
    """Check a row's vocabulary and the fields its type and status require."""
    if row.type not in set(RowType):
        out.add(f"{row.source}: unknown kind {row.type}")
    if row.status not in set(RowStatus):
        out.add(f"{row.source}: unknown status {row.status}")
    is_placed = row.type in {RowType.MOVE, RowType.SPLIT}
    is_composition = bool(
        row.destination
        and (package_suffix(row.destination) or "").split("/")[0] in COMPOSITION_ROOTS
    )
    if is_placed and not is_composition and row.epic not in tree.epics:
        out.add(f"{row.source}: names no documented epic")
    if row.source.startswith(GENESIS_PREFIX) and (
        row.type != RowType.KEEP or row.reason != GENESIS_KEEP_REASON
    ):
        out.add(f"{row.source}: Genesis must stay kept: {GENESIS_KEEP_REASON}")
    if row.type == RowType.KEEP and not row.reason:
        out.add(f"{row.source}: keep row has no reason")
    if row.type == RowType.DELETE and not (row.reason and row.deleted_by):
        out.add(f"{row.source}: delete row names no reason and later PR")
    has_choices = bool(row.candidates) or any(s.candidates for s in row.symbols)
    if row.status == RowStatus.BLOCKED and not (row.blocked_by and has_choices):
        out.add(f"{row.source}: blocked row names no owner decision and candidates")
    if row.type == RowType.MOVE and bool(row.destination) == bool(row.candidates):
        out.add(f"{row.source}: move row needs a destination or blocked candidates")


def row_destinations(row: Row) -> Iterator[tuple[str, str]]:
    """Yield ``(owner, path)`` for every whole-file path a row could claim."""
    if row.type == RowType.MOVE:
        for path in [row.destination] if row.destination else row.candidates:
            yield row.source, path


def symbol_targets(row: Row) -> Iterator[tuple[str, str, str]]:
    """Yield ``(owner, path, name)`` for every symbol destination of a split."""
    for symbol in row.symbols:
        paths = [symbol.destination] if symbol.destination else symbol.candidates
        for path in paths:
            yield f"{row.source}::{symbol.name}", path, symbol.name


def check_total(
    rows: Sequence[Row], scene_arrangement: RepositoryStructure, out: Violations
) -> None:
    counts = Counter(row.source for row in rows)
    files = {
        scene_arrangement.relative(path) for path in scene_arrangement.python_files()
    }
    for path in sorted(files - counts.keys()):
        out.add(f"{path}: module is missing from the map")
    for path in sorted(counts.keys() - files):
        out.add(f"{path}: row names a module that does not exist")
    for path, count in sorted(counts.items()):
        if count > 1:
            out.add(f"{path}: module appears {count} times")
    if sum(counts.values()) != len(files):
        out.add(f"map holds {sum(counts.values())} rows for {len(files)} modules")


def check_injective(rows: Sequence[Row], out: Violations) -> None:
    claims: dict[str, list[str]] = defaultdict(list)
    symbol_claims: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rows:
        for owner, path in row_destinations(row):
            claims[path].append(owner)
        for owner, path, name in symbol_targets(row):
            symbol_claims[(path, name)].append(owner)
    for path, owners in sorted(claims.items()):
        if len(owners) > 1:
            out.add(f"duplicate destination {path}: {', '.join(sorted(owners))}")
    for (path, name), owners in sorted(symbol_claims.items()):
        if len(owners) > 1:
            out.add(f"duplicate symbol {path}::{name}: {', '.join(sorted(owners))}")


def check_split(
    row: Row, scene_arrangement: RepositoryStructure, out: Violations
) -> None:
    path = scene_arrangement.root / row.source
    if not path.is_file():
        return
    defined = Counter(top_level_names(parse_source(path)))
    claimed = Counter([symbol.name for symbol in row.symbols] + list(row.leftovers))
    for name in sorted(claimed.keys() - defined.keys()):
        out.add(f"{row.source}: stale symbol {name} is not defined at the source")
    for name in sorted(defined.keys() - claimed.keys()):
        out.add(f"{row.source}: {name} is in neither symbols nor leftovers")
    for name, count in sorted(claimed.items()):
        if count > 1:
            out.add(f"{row.source}: {name} is claimed {count} times")


def rename_rows(document: dict[str, object]) -> Iterator[dict[str, object]]:
    for raw in _sequence(document.get("rows")):
        if isinstance(raw, dict):
            for rename in _sequence(raw.get("renames")):
                if isinstance(rename, dict):
                    yield rename


def rename_entries(
    document: dict[str, object],
) -> Iterator[tuple[str, tuple[str, ...], str, dict[str, object]]]:
    """Yield each rename's module, old scope, old name, and row."""
    for raw in _sequence(document.get("rows")):
        if not isinstance(raw, dict):
            continue
        module = dotted_module(str(raw["source"]))
        for rename in _sequence(raw.get("renames")):
            if not isinstance(rename, dict):
                continue
            old = str(rename.get("old"))
            suffix = old.removeprefix(f"{module}.").split(".")
            yield module, tuple(suffix[:-1]), suffix[-1], rename


def applied_name_map(
    document: dict[str, object],
) -> dict[tuple[str, tuple[str, ...], str], str]:
    """Return where the rename track moved each definition, keyed by its old path."""
    applied: dict[tuple[str, tuple[str, ...], str], str] = {}
    for module, scope, name, rename in rename_entries(document):
        if rename.get("applied_by") not in {"PR 11", "PR 12"}:
            continue
        if rename.get("new") is None:
            continue
        applied[(module, scope, name)] = str(rename["new"]).rsplit(".", 1)[-1]
    return applied


def current_qualified_name(
    module: str,
    scope: tuple[str, ...],
    name: str,
    applied: dict[tuple[str, tuple[str, ...], str], str],
) -> str:
    """Return the name a row's definition carries after the rename track."""
    renamed_scope = [
        applied.get((module, tuple(scope[:index]), segment), segment)
        for index, segment in enumerate(scope)
    ]
    renamed_name = applied.get((module, scope, name), name)
    return ".".join((module, *renamed_scope, renamed_name))


def check_renames(
    document: dict[str, object],
    scene_arrangement: RepositoryStructure,
    terms: frozenset[str],
    out: Violations,
) -> None:
    seen: Counter[str] = Counter()
    for rename in rename_rows(document):
        old = str(rename.get("old"))
        seen[old] += 1
        if rename.get("tag") not in set(RenameTag):
            out.add(f"{old}: unknown rename tag {rename.get('tag')}")
        new = rename.get("new")
        if new is None and not (rename.get("keep") or rename.get("blocked_by")):
            out.add(f"{old}: rename row has neither a replacement nor a keep")
        if new is not None and not rename.get("glossary"):
            out.add(f"{old}: replacement names no glossary term")
        if isinstance(new, str) and is_whole_name_ban(new.rpartition(".")[2], terms):
            out.add(f"{old}: replacement {new} is itself a banned name")
    for old, count in sorted(seen.items()):
        if count > 1:
            out.add(f"{old}: rename row appears {count} times")
    applied = applied_name_map(document)
    current = {
        current_qualified_name(module, scope, name, applied)
        for module, scope, name, _ in rename_entries(document)
    }
    for qualified in sorted(
        drift_definitions(scene_arrangement, terms).keys() - current
    ):
        out.add(f"{qualified}: drift name has no rename row")
    for path in scene_arrangement.python_files():
        relative = scene_arrangement.relative(path)
        module = dotted_module(relative)
        segments = Path(relative).with_suffix("").parts[2:]
        if module not in seen and any(banned_segment(s, terms) for s in segments):
            out.add(f"{module}: banned path segment has no rename row")


def check_tests(
    document: dict[str, object], scene_arrangement: RepositoryStructure, out: Violations
) -> None:
    """Hold the test table to the same total and injective rules as the modules."""
    entries = [
        item for item in _sequence(document.get("tests")) if isinstance(item, dict)
    ]
    sources = Counter(str(item.get("source")) for item in entries)
    files = {
        scene_arrangement.relative(path)
        for path in (scene_arrangement.root / "tests").rglob("*.py")
    }
    for path in sorted(files - sources.keys()):
        out.add(f"{path}: test module is missing from the map")
    for path in sorted(sources.keys() - files):
        out.add(f"{path}: test row names a file that does not exist")
    claims = Counter(
        str(path)
        for item in entries
        for path in ([item.get("destination")] + _sequence(item.get("candidates")))
        if path
    )
    for path, count in sorted(claims.items()):
        if count > 1:
            out.add(f"duplicate test destination {path}")
    for item in entries:
        source = str(item.get("source"))
        tier = Path(source).parts[1]
        for path in [item.get("destination")] + _sequence(item.get("candidates")):
            if path and Path(str(path)).parts[1:2] != (tier,):
                out.add(
                    f"{source}: destination {path} does not start with tests/{tier}/"
                )


def check_decisions(
    document: dict[str, object], rows: Sequence[Row], out: Violations
) -> None:
    declared = {
        str(item.get("id"))
        for item in _sequence(document.get("owner_decisions"))
        if isinstance(item, dict)
    }
    for row in rows:
        if row.blocked_by and row.blocked_by not in declared:
            out.add(f"{row.source}: unknown owner decision {row.blocked_by}")


def check_document(
    document: dict[str, object], scene_arrangement: RepositoryStructure
) -> list[str]:
    """Return every violation of one parsed map against one repository."""
    out = Violations()
    if document.get("schema_version") != SCHEMA_VERSION:
        out.add(f"schema_version is not {SCHEMA_VERSION}")
    rows = [
        parse_row(raw)
        for raw in _sequence(document.get("rows"))
        if isinstance(raw, dict)
    ]
    terms = banned_terms(scene_arrangement.glossary.read_text(encoding="utf-8"))
    tree = file_trees(scene_arrangement.file_trees.read_text(encoding="utf-8"))
    sources = [row.source for row in rows]
    if sources != sorted(sources):
        out.add("rows are not sorted by source")
    check_total(rows, scene_arrangement, out)
    check_injective(rows, out)
    check_decisions(document, rows, out)
    for row in rows:
        check_row_fields(row, tree, out)
        if row.type == RowType.SPLIT:
            check_split(row, scene_arrangement, out)
        if row.destination:
            check_destination(row.source, row.destination, tree, terms, out)
        for owner, path, _ in symbol_targets(row):
            symbol = next(s for s in row.symbols if owner.endswith(f"::{s.name}"))
            if symbol.destination:
                check_destination(owner, path, tree, terms, out)
    check_renames(document, scene_arrangement, terms, out)
    check_tests(document, scene_arrangement, out)
    return out.messages


def tracked_count(root: Path) -> int:
    """Count source files the way the plan's acceptance does, with ``find``."""
    result = subprocess.run(
        ("find", SOURCE_ROOT.as_posix(), "-name", "*.py"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return len(result.stdout.splitlines())


def run_check(root: Path, map_path: Path, stream: TextIO) -> int:
    """Print every violation and return a process-compatible exit status."""
    document = json.loads(map_path.read_text(encoding="utf-8"))
    violations = check_document(document, RepositoryStructure(root))
    rows = _sequence(document.get("rows"))
    total = tracked_count(root)
    if len(rows) != total:
        violations.append(f"map holds {len(rows)} rows; find counts {total} modules")
    for violation in violations:
        print(violation, file=stream)
    print(
        f"{len(rows)} rows, {total} modules, {len(violations)} violations", file=stream
    )
    return 1 if violations else 0


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).parents[4])
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("build", help="print the outline from ast")
    check = commands.add_parser("check", help="validate the map")
    check.add_argument("--map", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = parse_arguments(argv)
    match arguments.action:
        case "build":
            outline = build_source_outline(RepositoryStructure(arguments.root))
            json.dump(outline, sys.stdout, indent=2, sort_keys=True)
            print()
            return 0
        case _:
            map_path = arguments.map or arguments.root / MAP_PATH
            return run_check(arguments.root, map_path, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
