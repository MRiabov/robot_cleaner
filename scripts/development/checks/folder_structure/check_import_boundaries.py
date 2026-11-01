"""Static import rules for the robot-cleaner package.

Four rules, all read from the source tree:

- a feature imports only `shared/`, its own epic, and another epic's published
  modules or features its `README.md` `## Consumes` section declares;
- another epic's `infrastructure/` is never importable by a feature;
- an internal import names one module, never a package that re-exports;
- a third-party simulator API is imported only inside its backend, and only
  lazily, so a base install that has no simulator extra still imports every
  module.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"
DOCS_ROOT = REPOSITORY_ROOT / "docs"
SIMULATOR_BACKENDS = {
    "genesis": SOURCE_ROOT / "simulation" / "genesis",
    "mujoco": SOURCE_ROOT / "simulation" / "mujoco",
}
EPICS = frozenset(
    {"shared", "evaluation", "policy", "runtime", "simulation", "orchestration"}
)
NESTED_EPICS = frozenset({"simulation/scene"})

# A module outside a backend package must not import the backend package either.
# The third-party rule alone proves "no one imports the library", not "the
# policy and runtime never import a simulator". These three files are the
# composition layer the scenario split has not reached yet; the tuple is the
# whole exemption, so the list can only shrink.
INTERNAL_BACKEND_EXEMPTIONS: dict[str, frozenset[str]] = {
    "genesis": frozenset(
        {
            "orchestration/cli/main.py",
            "orchestration/scenarios/single_pane.py",
            "orchestration/scenarios/site_navigation.py",
        }
    ),
    "mujoco": frozenset(),
}
FEATURE_MARKER = "features"
CONSUMES_HEADING = "## Consumes"


@dataclass(frozen=True)
class RepositoryStructure:
    """The paths one check reads, so tests can point it at a small repository."""

    root: Path

    @property
    def source_root(self) -> Path:
        return self.root / "src" / "robot_cleaner"

    @property
    def docs_root(self) -> Path:
        return self.root / "docs"


@dataclass(frozen=True)
class Location:
    """Where one module sits in the epic and feature tree."""

    epic: str
    feature: str | None
    remainder: tuple[str, ...]


def _location(parts: tuple[str, ...]) -> Location | None:
    """Classify package parts after ``robot_cleaner`` as epic, feature, and rest."""
    if not parts or parts[0] not in EPICS:
        return None
    if FEATURE_MARKER in parts:
        index = parts.index(FEATURE_MARKER)
        if index + 1 >= len(parts):
            return None
        return Location(
            epic="/".join(parts[:index]),
            feature=parts[index + 1],
            remainder=parts[index + 2 :],
        )
    if len(parts) >= 2 and "/".join(parts[:2]) in NESTED_EPICS:
        return Location(epic="/".join(parts[:2]), feature=None, remainder=parts[2:])
    return Location(epic=parts[0], feature=None, remainder=parts[1:])


def _classify(path: Path, scene_arrangement: RepositoryStructure) -> Location | None:
    relative = path.relative_to(scene_arrangement.source_root)
    return _location(relative.parts[:-1])


def _consumes_text(scene_arrangement: RepositoryStructure, feature: str) -> str:
    """Return one feature's ``## Consumes`` section, or an empty string."""
    for readme in sorted(scene_arrangement.docs_root.rglob("README.md")):
        if FEATURE_MARKER not in readme.parts:
            continue
        if readme.parent.name.replace("-", "_") != feature:
            continue
        lines = readme.read_text(encoding="utf-8").splitlines()
        if CONSUMES_HEADING not in lines:
            return ""
        start = lines.index(CONSUMES_HEADING) + 1
        body: list[str] = []
        for line in lines[start:]:
            if line.startswith("## "):
                break
            body.append(line)
        return "\n".join(body)
    return ""


def _mentions(text: str, name: str) -> bool:
    """Match a feature or epic name as a whole word, in either spelling."""
    spellings = {name, name.replace("_", "-")}
    return any(
        re.search(rf"(?<![\w-]){re.escape(spelling)}(?![\w-])", text)
        for spelling in spellings
    )


def _epic_declared(text: str, epic: str) -> bool:
    """Whether a Consumes section names an epic or links into its package."""
    if _mentions(text, epic.split("/")[-1]):
        return True
    return f"/{epic}/" in text or f"robot_cleaner/{epic}/" in text


def _feature_declared(text: str, feature: str) -> bool:
    """Whether a Consumes section names a feature or its source directory."""
    return _mentions(text, feature) or f"/{FEATURE_MARKER}/{feature}/" in text


def _same_epic(first: str, second: str) -> bool:
    """The scene is nested in simulation, so the top-level package is the epic."""
    return first.split("/")[0] == second.split("/")[0]


def _declared(text: str, target: Location) -> bool:
    if target.feature is not None:
        return _feature_declared(text, target.feature)
    return _epic_declared(text, target.epic)


def _robot_cleaner_imports(
    path: Path, scene_arrangement: RepositoryStructure
) -> tuple[str, ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(_absolute(node.module, node.level, path, scene_arrangement))
        elif isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
    return tuple(name for name in imports if name.startswith("robot_cleaner."))


def _absolute(
    module: str, level: int, path: Path, scene_arrangement: RepositoryStructure
) -> str:
    if level == 0:
        return module
    package = list(path.relative_to(scene_arrangement.source_root).parts[:-1])
    anchor = package[: len(package) - level + 1]
    return ".".join(["robot_cleaner", *anchor, module])


def _feature_problems(scene_arrangement: RepositoryStructure) -> list[str]:
    """Report every undeclared cross-epic import and foreign infrastructure use."""
    problems: list[str] = []
    for path in sorted(scene_arrangement.source_root.rglob("*.py")):
        importer = _classify(path, scene_arrangement)
        if importer is None or importer.feature is None:
            continue
        consumes = _consumes_text(scene_arrangement, importer.feature)
        for imported in _robot_cleaner_imports(path, scene_arrangement):
            parts = tuple(imported.split(".")[1:])
            target = _location(parts)
            if target is None or _same_epic(importer.epic, target.epic):
                continue
            relative_path = path.relative_to(scene_arrangement.root)
            if target.remainder[:1] == ("infrastructure",):
                problems.append(
                    f"{relative_path} imports {target.epic} infrastructure {imported}"
                )
            elif target.epic != "shared" and not _declared(consumes, target):
                problems.append(
                    f"{relative_path} imports undeclared {target.epic} "
                    f"feature {imported}"
                )
    return problems


def _package_import_problems(scene_arrangement: RepositoryStructure) -> list[str]:
    """Disallow package-root symbol imports and implicit re-export contracts."""
    package_modules = {
        ".".join(path.parent.relative_to(scene_arrangement.root / "src").parts)
        for path in scene_arrangement.source_root.rglob("__init__.py")
    }
    return [
        f"{path.relative_to(scene_arrangement.root)} imports package {imported}"
        for path in scene_arrangement.source_root.rglob("*.py")
        for imported in _robot_cleaner_imports(path, scene_arrangement)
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


def _simulator_import_problems(scene_arrangement: RepositoryStructure) -> list[str]:
    """Each backend is the only place its own third-party API may be imported."""
    problems: list[str] = []
    for path in sorted(scene_arrangement.source_root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for backend, job_site_edge in _simulator_boundaries(scene_arrangement).items():
            if path.is_relative_to(job_site_edge) or not _imports_api(tree, backend):
                continue
            problems.append(
                f"{path.relative_to(scene_arrangement.source_root)} imports the {backend} API "
                f"outside {job_site_edge.relative_to(scene_arrangement.root).as_posix()}"
            )
    return problems


def _internal_backend_problems(scene_arrangement: RepositoryStructure) -> list[str]:
    """A module outside a backend package may not import that package."""
    problems: list[str] = []
    for path in sorted(scene_arrangement.source_root.rglob("*.py")):
        relative = path.relative_to(scene_arrangement.source_root).as_posix()
        for backend, boundary in _simulator_boundaries(scene_arrangement).items():
            if path.is_relative_to(boundary):
                continue
            imports = _robot_cleaner_imports(path, scene_arrangement)
            if not any(
                name == f"robot_cleaner.simulation.{backend}"
                or name.startswith(f"robot_cleaner.simulation.{backend}.")
                for name in imports
            ):
                continue
            if relative in INTERNAL_BACKEND_EXEMPTIONS[backend]:
                continue
            problems.append(
                f"{path.relative_to(scene_arrangement.source_root)} imports the {backend} "
                "backend outside its package"
            )
    return problems


def _simulator_laziness_problems(scene_arrangement: RepositoryStructure) -> list[str]:
    """A base install without a simulator extra still imports every module."""
    problems: list[str] = []
    for path in sorted(scene_arrangement.source_root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for backend in _simulator_boundaries(scene_arrangement):
            if _imports_api_at_module_scope(tree, backend):
                problems.append(
                    f"{path.relative_to(scene_arrangement.source_root)} imports {backend} at "
                    "module scope; a base install has no sim extra"
                )
    return problems


def _simulator_boundaries(scene_arrangement: RepositoryStructure) -> dict[str, Path]:
    return {
        backend: scene_arrangement.source_root / "simulation" / backend
        for backend in SIMULATOR_BACKENDS
    }


def main() -> int:
    scene_arrangement = RepositoryStructure(REPOSITORY_ROOT)
    problems = (
        _feature_problems(scene_arrangement)
        + _package_import_problems(scene_arrangement)
        + _simulator_import_problems(scene_arrangement)
        + _simulator_laziness_problems(scene_arrangement)
        + _internal_backend_problems(scene_arrangement)
    )
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
