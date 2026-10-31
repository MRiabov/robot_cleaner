"""Check `docs/glossary.md` against itself.

`docs/glossary.md` is both the rule and its first subject: the Don't say table
binds the document that contains it. That is checkable because the document is
structured - an entry is a heading followed by its description and a `---`
separator - so the check reads descriptions only, never the table, the bans
themselves, or a worked example.

The same document links to its own headings and names the code that carries its
terms, so the check also resolves every in-document link and every `In code:`
pointer.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import re
from pathlib import Path

from scripts.development.checks.docs.check_dont_say import parse_rules, scan_text

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
GLOSSARY = REPOSITORY_ROOT / "docs" / "glossary.md"
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"

ENTRY_HEADING = "#### "
SEPARATOR = "---"


def _lines() -> list[str]:
    return GLOSSARY.read_text().splitlines()


def _headings(lines: list[str]) -> list[str]:
    return [re.sub(r"^#+\s*", "", line) for line in lines if line.startswith("#")]


def _descriptions(lines: list[str]) -> list[tuple[int, str]]:
    """Every entry description, joined to one line with its starting line number."""
    descriptions: list[tuple[int, str]] = []
    start: int | None = None
    body: list[str] = []
    for number, line in enumerate(lines, start=1):
        if line.startswith("#"):
            if start is not None:
                descriptions.append((start, " ".join(body)))
            start = number if line.startswith(ENTRY_HEADING) else None
            body = []
        elif start is not None and (
            line.strip() == SEPARATOR or line.startswith("## ")
        ):
            descriptions.append((start, " ".join(body)))
            start = None
            body = []
        elif start is not None and not line.startswith(("`In code:`", "|")):
            body.append(line)
    if start is not None:
        descriptions.append((start, " ".join(body)))
    return descriptions


def _masked(text: str) -> str:
    """Blank the quoted words a description names rather than uses."""
    return re.sub(r'"[^"]*"', lambda match: " " * len(match.group()), text)


def _term_problems() -> list[str]:
    """No description may use a banned word outside a permitted phrase."""
    rules = parse_rules(GLOSSARY.read_text())

    problems: list[str] = []
    for heading_line, text in _descriptions(_lines()):
        text = _masked(text)
        for occurrence in scan_text(text, rules):
            context = text[max(0, occurrence.start - 45) : occurrence.end + 45].strip()
            problems.append(
                f"docs/glossary.md:{heading_line}: description uses "
                f"{occurrence.ban.phrase!r}: ...{context}..."
            )
    return problems


def _link_problems() -> list[str]:
    """Every in-document link points at a heading that exists."""
    text = GLOSSARY.read_text()
    slugs = {
        re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
        for heading in _headings(_lines())
    }
    return [
        f"docs/glossary.md links to missing heading #{target}"
        for target in sorted(
            {target for target in re.findall(r"\]\(#([a-z0-9-]+)\)", text)} - slugs
        )
    ]


def _code_pointer_problems() -> list[str]:
    """Every `In code:` reference names something the source carries today."""
    source = "\n".join(path.read_text() for path in sorted(SOURCE_ROOT.rglob("*.py")))
    problems: list[str] = []
    for line in GLOSSARY.read_text().splitlines():
        if not line.startswith("`In code:`"):
            continue
        for reference in re.findall(r"`([^`]+)`", line):
            if reference == "In code:" or " " in reference:
                continue
            if "/" in reference:
                candidates = (SOURCE_ROOT / reference, REPOSITORY_ROOT / reference)
                if not any(path.exists() for path in candidates):
                    problems.append(
                        f"docs/glossary.md names missing path {reference!r}"
                    )
                continue
            symbol = reference.removesuffix("()").split(".")[-1]
            if not re.search(rf"(?<![\w]){re.escape(symbol)}(?![\w])", source):
                problems.append(f"docs/glossary.md names missing symbol {reference!r}")
    return problems


def main() -> int:
    problems = _term_problems() + _link_problems() + _code_pointer_problems()
    for problem in problems:
        print(f"ERROR: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
