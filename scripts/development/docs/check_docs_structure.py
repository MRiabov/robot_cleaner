"""Gate the shape of the documentation tree.

Five rules, all read from `docs/`:

- the area set is the documented one: the same top-level files and
  cross-cutting directories, and the same closed list of epics;
- every directory has a `README.md`, every epic and cross-cutting area that
  records decisions has an `ADR.md`, and every feature has its six documents;
- a feature's documents use their closed `##` set, an epic's `README.md`
  carries its exit condition, and the router keeps its three sections;
- every document is reachable from `docs/README.md` by relative links;
- no document is over the hard line limit, and one over the warning limit is
  named.

The rules are stated in `docs/docs-conventions.md`; this program is their gate.
Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DOCS_ROOT = REPOSITORY_ROOT / "docs"
ROUTER = "README.md"

TOP_LEVEL_FILES = frozenset(
    {
        "README.md",
        "docs-conventions.md",
        "development-context.md",
        "development-plan.md",
        "development-principles.md",
        "glossary.md",
        "prd.md",
    }
)
EPICS = ("simulation", "policy", "runtime", "evaluation", "shared")
CROSS_CUTTING = (
    "general-architecture",
    "infrastructure",
    "hardware",
    "reference",
    "paper",
    "todo",
)
DECIDING_AREAS = frozenset(
    {"general-architecture", "infrastructure", "hardware", "reference", "todo"}
)
DECIDING_EPICS = frozenset({"simulation", "policy", "runtime", "evaluation"})
EXIT_CONDITION = "Closes when"
FEATURE_FILES = (
    "README.md",
    "requirements.md",
    "data-models.md",
    "ADR.md",
    "testing.md",
    "file-trees.md",
)
QUESTION_SECTIONS = ("Open questions", "Resolved questions")
WARNING_LINES = 800
FAILURE_LINES = 1200
EXEMPT_SIZE = frozenset({"glossary.md"})
MEDIA_DIRECTORIES = frozenset({"images", "figures", "generated"})
STEP_REQUIRED = (
    "Purpose",
    "Trigger",
    "Pre",
    "Must not",
    "Do",
    "Persist",
    "Fail",
    "Out",
    "Invariants",
)
STEP_OPTIONAL = ("Reads", "Loads", "Sends", "Calls", "Parallelism")
STEP_NAME = re.compile(r"^\d\d-[a-z0-9-]+\.md$")
DECISION_ENTRY = re.compile(r"^### (\d\d)\. \S")
LINK = re.compile(r"\]\(([^)\s]+)")

CLOSED_HEADINGS: dict[str, frozenset[str]] = {
    "README.md": frozenset({"What this is", "Read next", "Consumes", "Owns"}),
    "requirements.md": frozenset(
        {"Outcome", "Requirements", "Acceptance", "Out of scope"}
    ),
    "data-models.md": frozenset({"Models", "Enums", "Invariants"}),
    "architecture.md": frozenset({"Context", "Flow", "Failure behaviour"}),
    "contract.md": frozenset(
        {"Published data models", "Published functions", "Do not publish"}
    ),
    "storage.md": frozenset({"Records", "Paths", "Retention"}),
    "behaviour.md": frozenset(
        {"Visible behaviour", "Motion behaviour", "Failure behaviour"}
    ),
    "verification.md": frozenset({"Cases", "Verdict"}),
    "file-trees.md": frozenset({"Owned", "Documents", "Shared", "Generated"}),
    "00-end-to-end.md": frozenset(
        {"Why a sequence", "Steps", "Flow", "Supporting documents", "What is not here"}
    ),
    "io-contracts.md": frozenset(
        {"Step contracts", "Sub-step contracts", "Invariants"}
    ),
}
TESTING_HEADINGS = frozenset({"E2E", "Integration"})
ROUTER_HEADINGS = frozenset({"What this is", "Read next", "Canonical references"})


@dataclass(frozen=True)
class Problem:
    """One rule violation, located by the path a reader can open."""

    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.where}: {self.message}"


def _relative(path: Path, docs_root: Path) -> str:
    return path.relative_to(docs_root.parent).as_posix()


def _headings(path: Path, level: int) -> list[str]:
    marker = "#" * level + " "
    return [
        line[len(marker) :].strip()
        for line in _text(path).splitlines()
        if line.startswith(marker)
    ]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _kind(directory: Path, docs_root: Path) -> str:
    """Name the directory's role, which decides the documents it must hold."""
    relative = directory.relative_to(docs_root)
    if not relative.parts:
        return "root"
    top = relative.parts[0]
    if len(relative.parts) == 1:
        if top in CROSS_CUTTING:
            return "area"
        if top in EPICS:
            return "epic"
        return "unknown"
    if (directory / "requirements.md").exists():
        return "feature"
    if _is_step_directory(directory, docs_root):
        return "steps"
    return "container"


def _is_step_directory(directory: Path, docs_root: Path) -> bool:
    parts = directory.relative_to(docs_root).parts
    if parts[-1] == "steps":
        return True
    return len(parts) > 1 and parts[-1] == "testing" and parts[-2] == "steps"


def _in_cross_cutting_area(path: Path, docs_root: Path) -> bool:
    return path.relative_to(docs_root).parts[0] in CROSS_CUTTING


def _epic_readmes(docs_root: Path) -> Iterable[Path]:
    """Top-level epic READMEs and the nested epics, which hold `features/`."""
    for directory in sorted(docs_root.rglob("*")):
        if not directory.is_dir() or not (directory / "README.md").exists():
            continue
        top = directory.relative_to(docs_root).parts[0]
        at_top = directory.parent == docs_root and top in EPICS and top != "shared"
        nested = (directory / "features").is_dir()
        if at_top or nested:
            yield directory / "README.md"


def _top_level_problems(docs_root: Path) -> list[Problem]:
    expected = TOP_LEVEL_FILES | frozenset(EPICS) | frozenset(CROSS_CUTTING)
    actual = {entry.name for entry in docs_root.iterdir()}
    problems = [
        Problem(
            _relative(docs_root, docs_root), f"undocumented entry {name!r} in docs/"
        )
        for name in sorted(actual - expected)
    ]
    problems.extend(
        Problem(
            _relative(docs_root, docs_root), f"documented entry {name!r} is missing"
        )
        for name in sorted(expected - actual)
    )
    return problems


def _readme_problems(docs_root: Path) -> list[Problem]:
    problems: list[Problem] = []
    for directory in sorted(path for path in docs_root.rglob("*") if path.is_dir()):
        name = directory.name
        if name in MEDIA_DIRECTORIES:
            continue
        if _is_step_directory(directory, docs_root):
            continue
        readme = directory / "README.md"
        if not readme.exists():
            problems.append(
                Problem(_relative(directory, docs_root), "has no README.md")
            )
            continue
        if (
            _kind(directory, docs_root) == "container"
            and not _in_cross_cutting_area(readme, docs_root)
            and "Read next" not in _headings(readme, 2)
        ):
            problems.append(
                Problem(_relative(readme, docs_root), "README has no '## Read next'")
            )
    return problems


def _area_problems(docs_root: Path) -> list[Problem]:
    problems: list[Problem] = []
    for name in EPICS:
        if name in DECIDING_EPICS and not (docs_root / name / "ADR.md").exists():
            problems.append(
                Problem(_relative(docs_root / name, docs_root), "has no ADR.md")
            )
    for name in CROSS_CUTTING:
        if name in DECIDING_AREAS and not (docs_root / name / "ADR.md").exists():
            problems.append(
                Problem(_relative(docs_root / name, docs_root), "has no ADR.md")
            )
    for readme in _epic_readmes(docs_root):
        problem = _readme_required_sections(readme, docs_root, EXIT_CONDITION)
        if problem is not None:
            problems.append(problem)
    return problems


def _readme_required_sections(
    readme: Path, docs_root: Path, required: str
) -> Problem | None:
    headings = _headings(readme, 2)
    if "Read next" not in headings:
        return Problem(_relative(readme, docs_root), "README has no '## Read next'")
    if required not in headings:
        return Problem(_relative(readme, docs_root), f"README needs '## {required}'")
    return None


def _feature_problems(docs_root: Path) -> list[Problem]:
    problems: list[Problem] = []
    for directory in sorted(path for path in docs_root.rglob("*") if path.is_dir()):
        if _kind(directory, docs_root) != "feature":
            continue
        for name in FEATURE_FILES:
            if not (directory / name).exists():
                problems.append(
                    Problem(_relative(directory, docs_root), f"has no {name}")
                )
    return problems


def _heading_problems(docs_root: Path) -> list[Problem]:
    problems: list[Problem] = []
    for path in sorted(docs_root.rglob("*.md")):
        problems.extend(_closed_set_problems(path, docs_root))
        problems.extend(_question_order_problems(path, docs_root))
        if path.name == "ADR.md":
            problems.extend(_decision_problems(path, docs_root))
        elif path.name == "todo.md":
            problems.extend(
                Problem(
                    _relative(path, docs_root), f"a ledger has a '## {heading}' section"
                )
                for heading in _headings(path, 2)
            )
    return problems


def _closed_set_problems(path: Path, docs_root: Path) -> list[Problem]:
    relative = path.relative_to(docs_root)
    if path == docs_root / ROUTER:
        return _set_problems(path, docs_root, ROUTER_HEADINGS)
    if path.parent == docs_root:
        return []
    if _in_cross_cutting_area(path, docs_root):
        return []
    if _kind(path.parent, docs_root) == "steps" or path.parent.name == "testing":
        return _step_set_problems(path, docs_root)
    if _kind(path.parent, docs_root) != "feature":
        return []
    if path.name == "testing.md":
        return _testing_set_problems(path, docs_root)
    expected = CLOSED_HEADINGS.get(relative.name)
    if expected is None:
        return []
    return _set_problems(path, docs_root, expected)


def _step_set_problems(path: Path, docs_root: Path) -> list[Problem]:
    if path.parent.name == "testing":
        return _testing_set_problems(path, docs_root, name_rule=False)
    if path.name == "todo.md":
        return []
    if path.name in CLOSED_HEADINGS:
        return _set_problems(path, docs_root, CLOSED_HEADINGS[path.name])
    if not STEP_NAME.match(path.name):
        return [
            Problem(
                _relative(path, docs_root),
                "a step document is named '<NN>-<capability>.md'",
            )
        ]
    headings = _headings(path, 2)
    allowed = frozenset(STEP_REQUIRED) | frozenset(STEP_OPTIONAL)
    problems = [
        Problem(
            _relative(path, docs_root),
            f"step document has an undeclared '## {heading}'",
        )
        for heading in headings
        if heading not in allowed
    ]
    problems.extend(
        Problem(_relative(path, docs_root), f"step document has no '## {heading}'")
        for heading in STEP_REQUIRED
        if heading not in headings
    )
    return problems


def _testing_set_problems(
    path: Path, docs_root: Path, *, name_rule: bool = True
) -> list[Problem]:
    problems = _set_problems(path, docs_root, TESTING_HEADINGS, subset=True)
    if name_rule and not _headings(path, 2):
        problems.append(
            Problem(
                _relative(path, docs_root),
                "testing.md needs '## E2E' or '## Integration'",
            )
        )
    return problems


def _set_problems(
    path: Path, docs_root: Path, expected: frozenset[str], *, subset: bool = False
) -> list[Problem]:
    problems: list[Problem] = []
    present = _headings(path, 2)
    extra = set(present) - expected - set(QUESTION_SECTIONS)
    problems.extend(
        Problem(_relative(path, docs_root), f"undeclared '## {heading}' section")
        for heading in sorted(extra)
    )
    if subset:
        return problems
    problems.extend(
        Problem(_relative(path, docs_root), f"missing '## {heading}' section")
        for heading in sorted(expected - set(present))
    )
    return problems


def _question_order_problems(path: Path, docs_root: Path) -> list[Problem]:
    present = _headings(path, 2)
    if "Open questions" in present and "Resolved questions" in present:
        if present.index("Open questions") > present.index("Resolved questions"):
            return [
                Problem(
                    _relative(path, docs_root),
                    "'## Open questions' precedes '## Resolved questions'",
                )
            ]
    return []


def _decision_problems(path: Path, docs_root: Path) -> list[Problem]:
    problems = [
        Problem(
            _relative(path, docs_root), f"ADR section '## {heading}' is not a decision"
        )
        for heading in _headings(path, 2)
        if heading not in QUESTION_SECTIONS
    ]
    numbers: list[int] = []
    for line in _text(path).splitlines():
        if not line.startswith("### "):
            continue
        match = DECISION_ENTRY.match(line)
        if match is None:
            problems.append(
                Problem(
                    _relative(path, docs_root), f"malformed decision entry {line!r}"
                )
            )
            continue
        numbers.append(int(match.group(1)))
    if numbers != list(range(1, len(numbers) + 1)):
        problems.append(
            Problem(
                _relative(path, docs_root),
                "decisions are numbered from 01 without a gap",
            )
        )
    return problems


def _link_targets(path: Path, docs_root: Path) -> list[Path]:
    targets: list[Path] = []
    for match in LINK.finditer(_text(path)):
        target = match.group(1)
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        resolved = (path.parent / target.split("#")[0]).resolve()
        if (
            resolved.suffix == ".md"
            and resolved.is_file()
            and resolved.is_relative_to(docs_root.resolve())
        ):
            targets.append(resolved)
    return targets


def _reachability_problems(docs_root: Path) -> list[Problem]:
    reached: set[Path] = set()
    pending = [(docs_root / ROUTER).resolve()]
    while pending:
        path = pending.pop()
        if path in reached:
            continue
        reached.add(path)
        pending.extend(_link_targets(path, docs_root))
    return [
        Problem(_relative(path, docs_root), "is not reachable from docs/README.md")
        for path in sorted(docs_root.rglob("*.md"))
        if path.resolve() not in reached
    ]


def _size_findings(docs_root: Path) -> tuple[list[Problem], list[Problem]]:
    failures: list[Problem] = []
    warnings: list[Problem] = []
    for path in sorted(docs_root.rglob("*.md")):
        if path.name in EXEMPT_SIZE:
            continue
        lines = len(_text(path).splitlines())
        if lines > FAILURE_LINES:
            failures.append(
                Problem(
                    _relative(path, docs_root),
                    f"is {lines} lines; the limit is {FAILURE_LINES}",
                )
            )
        elif lines > WARNING_LINES:
            warnings.append(
                Problem(
                    _relative(path, docs_root),
                    f"is {lines} lines; split it before {FAILURE_LINES}",
                )
            )
    return failures, warnings


def check_tree(docs_root: Path = DOCS_ROOT) -> tuple[Problem, ...]:
    """Return every structural violation under *docs_root*."""
    size_failures, _ = _size_findings(docs_root)
    problems = (
        _top_level_problems(docs_root)
        + _readme_problems(docs_root)
        + _area_problems(docs_root)
        + _feature_problems(docs_root)
        + _heading_problems(docs_root)
        + _reachability_problems(docs_root)
        + size_failures
    )
    return tuple(problems)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--docs-root",
        type=Path,
        default=DOCS_ROOT,
        help="the documentation tree to check (default: the repository's docs/)",
    )
    arguments = parser.parse_args(argv)
    docs_root: Path = arguments.docs_root

    _, warnings = _size_findings(docs_root)
    for warning in warnings:
        print(f"WARNING: {warning}")

    problems = check_tree(docs_root)
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
