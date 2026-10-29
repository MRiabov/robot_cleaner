"""The glossary's own vocabulary, links, and code pointers.

`docs/glossary.md` is both the rule and its first subject: the Don't say table
binds the document that contains it. That is checkable because the document is
structured - an entry is a heading followed by its description and a `---`
separator - so the check reads descriptions only, never the table, the bans
themselves, or a worked example.
"""

from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[3]
GLOSSARY = REPOSITORY_ROOT / "docs" / "glossary.md"
SOURCE_ROOT = REPOSITORY_ROOT / "src" / "robot_cleaner"

BAN_HEADING = "## Don't say"
ENTRY_HEADING = "#### "
SEPARATOR = "---"

# A banned word may appear inside a phrase the document itself permits, such as
# "mounting surface", or in a concept it names only to deny, such as a world
# model the policy does not have.
DENIED_CONCEPTS = ("world model",)


def _lines() -> list[str]:
    return GLOSSARY.read_text().splitlines()


def _ban_table(lines: list[str]) -> tuple[int, int]:
    start = next(i for i, line in enumerate(lines) if line == BAN_HEADING)
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    return start, end


def _rows(lines: list[str]) -> list[tuple[str, str]]:
    start, end = _ban_table(lines)
    return [
        (cells[0], cells[1])
        for line in lines[start:end]
        if line.startswith("| ")
        and "---" not in line
        and not line.startswith("| Don't")
        for cells in [(line.strip().strip("|").split("|"))]
        if len(cells) == 2
    ]


def _banned(words: str) -> list[str]:
    return [w.strip().strip("`") for w in words.split("/") if w.strip(" `")]


def _headings(lines: list[str]) -> list[str]:
    return [re.sub(r"^#+\s*", "", line) for line in lines if line.startswith("#")]


def _permitted(say: str, headings: list[str]) -> list[str]:
    phrases = [heading.lower() for heading in headings if " " in heading]
    for part in re.split(r",|/|—|;|:", say):
        part = re.sub(r"\b(say which|name the|or)\b", " ", part)
        part = " ".join(part.split()).strip("` ").lower()
        if part and len(part.split()) <= 4:
            phrases.append(part)
    return phrases + list(DENIED_CONCEPTS)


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


def _occurrences(phrase: str, text: str) -> list[tuple[int, int]]:
    pattern = rf"(?<![\w-]){re.escape(phrase)}(?![\w-])"
    return [(m.start(), m.end()) for m in re.finditer(pattern, text, re.IGNORECASE)]


def test_descriptions_use_only_permitted_terms() -> None:
    """No description may use a banned word outside a permitted phrase."""
    lines = _lines()
    rows = _rows(lines)
    banned_words = [word for words, _ in rows for word in _banned(words)]
    permitted = _permitted(" ".join(say for _, say in rows), _headings(lines))

    offenders: list[str] = []
    for heading_line, text in _descriptions(lines):
        text = re.sub(r"`[^`]*`", lambda m: " " * len(m.group()), text)
        text = re.sub(r'"[^"]*"', lambda m: " " * len(m.group()), text)
        allowed = [span for phrase in permitted for span in _occurrences(phrase, text)]
        for word in banned_words:
            for start, end in _occurrences(word, text):
                if any(low <= start < high for low, high in allowed):
                    continue
                context = text[max(0, start - 45) : end + 45].strip()
                offenders.append(f"line {heading_line}: {word!r} in ...{context}...")
    assert offenders == [], "banned words in glossary descriptions:\n" + "\n".join(
        offenders
    )


def test_links_resolve_to_a_heading() -> None:
    """Every in-document link points at a heading that exists."""
    text = GLOSSARY.read_text()
    slugs = {
        re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
        for heading in _headings(_lines())
    }
    missing = sorted(
        {target for target in re.findall(r"\]\(#([a-z0-9-]+)\)", text)} - slugs
    )
    assert missing == [], f"links to headings that do not exist: {missing}"


def test_in_code_references_exist() -> None:
    """Every `In code:` reference names something the source carries today."""
    source = "\n".join(path.read_text() for path in sorted(SOURCE_ROOT.rglob("*.py")))
    missing: list[str] = []
    for line in GLOSSARY.read_text().splitlines():
        if not line.startswith("`In code:`"):
            continue
        for reference in re.findall(r"`([^`]+)`", line):
            if reference == "In code:" or " " in reference:
                continue
            if "/" in reference:
                candidates = (SOURCE_ROOT / reference, REPOSITORY_ROOT / reference)
                if not any(path.exists() for path in candidates):
                    missing.append(reference)
                continue
            symbol = reference.removesuffix("()").split(".")[-1]
            if not re.search(rf"(?<![\w]){re.escape(symbol)}(?![\w])", source):
                missing.append(reference)
    assert missing == [], f"`In code:` references absent from src/: {missing}"
