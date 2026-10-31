"""Report the glossary's Don't say terms in governed documents.

`docs/glossary.md` owns the list: its `## Don't say` table maps a banned bare
term to the term to use instead. This module reads that table and reports every
use that no permitted phrase covers.

The scan reads prose one paragraph at a time, so a phrase that Markdown
wrapping splits across two lines still covers its words. Backticked spans name
code as it exists today and are skipped by default; `--inline-code` and
`--code` check identifiers and paths once the code carries the glossary's
names. A block quotation is another author's words, so it is not scanned.

The check is not wired into `just check`, pre-commit, or CI yet. The prose scan
is clean; inline code and code still carry uses that the code move rewrites, and
the gate is wired when that move lands.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import argparse
import bisect
import io
import re
import subprocess
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

DONT_SAY_HEADING = "## Don't say"
GOVERNED_MARKDOWN_ROOTS = (
    "AGENTS.md",
    "README.md",
    ".github",
    "assets",
    "docs",
    "tests",
)
EXCLUDED_MARKDOWN_PREFIXES = ("plans/",)
GOVERNED_CODE_ROOTS = ("src", "scripts")
# The checker and its unit tests quote banned terms on purpose.
EXCLUDED_CODE_PATHS = ("scripts/development/check_dont_say.py",)
# A row that describes a class of ban rather than naming one phrase.
SKIPPED_ROW_PREFIX = "a bare stage code"
# Concepts a document names only to deny.
DENIED_CONCEPTS = ("world model",)
MAX_PERMITTED_WORDS = 6

_SEPARATORS = (" / ", ",", ";", ":", "—", " or ")
_INSTRUCTION_PREFIX = re.compile(r"^(?:or|say which|name the)\s+")
_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_BLOCK_QUOTE_LINE = re.compile(r"^[ \t]*>.*$", re.MULTILINE)
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


@dataclass(frozen=True)
class Ban:
    """One banned bare term and the term that replaces it."""

    phrase: str
    say: str


@dataclass(frozen=True)
class Occurrence:
    """One uncovered use of a ban in a scanned text."""

    start: int
    end: int
    ban: Ban


@dataclass(frozen=True)
class Rule:
    """A compiled phrase."""

    phrase: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class BanRule:
    """A compiled ban and the row it came from."""

    ban: Ban
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class Rules:
    """The parsed table plus the phrases that cover a banned word."""

    bans: tuple[Ban, ...]
    permitted: tuple[str, ...]
    ban_rules: tuple[BanRule, ...]
    permitted_rules: tuple[Rule, ...]
    table_lines: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Paragraph:
    """One scan unit: a paragraph, a table row, or a heading."""

    numbers: tuple[int, ...]
    text: str
    starts: tuple[int, ...]


@dataclass(frozen=True)
class Hit:
    """One rendered finding."""

    path: Path
    line: int
    ban: Ban
    text: str


def _table_cells(line: str) -> tuple[str, ...] | None:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    return tuple(cell.strip() for cell in stripped.strip("|").split("|"))


def _is_header(cells: tuple[str, ...]) -> bool:
    return len(cells) >= 2 and (cells[0].lower(), cells[1].lower()) == (
        "don't say",
        "say",
    )


def _is_separator(cells: tuple[str, ...]) -> bool:
    return all(set(cell) <= set("-: ") and cell for cell in cells)


def _split_top_level(cell: str, separators: Sequence[str]) -> tuple[str, ...]:
    """Split *cell* on *separators* outside brackets and backticks."""
    parts: list[str] = []
    buffer: list[str] = []
    depth = 0
    index = 0
    while index < len(cell):
        character = cell[index]
        if character in "([{`":
            depth += 1
        elif character in ")]}`":
            depth = max(0, depth - 1)
        if depth == 0:
            separator = next(
                (item for item in separators if cell.startswith(item, index)), None
            )
            if separator is not None:
                parts.append("".join(buffer))
                buffer = []
                index += len(separator)
                continue
        buffer.append(character)
        index += 1
    parts.append("".join(buffer))
    return tuple(part.strip() for part in parts if part.strip())


def _normalise(text: str) -> str:
    text = text.replace("`", "")
    text = re.sub(r"\([^)]*\)", " ", text)
    return " ".join(text.split()).strip().lower()


def _prose_pattern(phrase: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(word) for word in phrase.split())
    return re.compile(rf"(?<![\w-]){body}(?![\w-])", re.IGNORECASE)


def _permitted_phrases(bans: Sequence[Ban], glossary: str) -> tuple[str, ...]:
    banned = {ban.phrase for ban in bans}
    permitted: set[str] = set(DENIED_CONCEPTS)
    for ban in bans:
        for part in _split_top_level(ban.say, _SEPARATORS):
            candidate = _INSTRUCTION_PREFIX.sub("", _normalise(part))
            if not candidate or candidate in banned:
                continue
            if len(candidate.split()) > MAX_PERMITTED_WORDS:
                continue
            permitted.add(candidate)
    for line in glossary.splitlines():
        if not line.startswith("#"):
            continue
        heading = _normalise(re.sub(r"^#+\s*", "", line))
        if " " in heading:
            permitted.add(heading)
    return tuple(sorted(permitted))


def parse_rules(glossary: str) -> Rules:
    """Parse the Don't say table and the phrases that cover a banned word."""
    lines = glossary.splitlines()
    heading = next(
        (index for index, line in enumerate(lines) if line.strip() == DONT_SAY_HEADING),
        None,
    )
    if heading is None:
        raise ValueError(f'glossary is missing the "{DONT_SAY_HEADING}" heading')
    end = next(
        (
            index
            for index in range(heading + 1, len(lines))
            if lines[index].startswith("## ")
        ),
        len(lines),
    )

    header_seen = False
    rows: list[tuple[str, str]] = []
    for offset in range(heading + 1, end):
        cells = _table_cells(lines[offset])
        if cells is None:
            continue
        if _is_header(cells):
            header_seen = True
            continue
        if _is_separator(cells):
            continue
        if len(cells) != 2:
            raise ValueError(
                f"glossary line {offset + 1}: expected two table cells, got {len(cells)}"
            )
        rows.append((cells[0], cells[1]))
    if not header_seen:
        raise ValueError("glossary Don't say table has no | Don't say | Say | header")
    if not rows:
        raise ValueError("glossary Don't say table has no data rows")

    bans: list[Ban] = []
    seen: set[str] = set()
    for left, right in rows:
        if left.lower().startswith(SKIPPED_ROW_PREFIX):
            continue
        say = " ".join(right.split())
        for raw in _split_top_level(left, (" / ", ",")):
            phrase = _normalise(raw)
            if not phrase or phrase in seen:
                continue
            seen.add(phrase)
            bans.append(Ban(phrase=phrase, say=say))

    permitted = _permitted_phrases(bans, glossary)
    return Rules(
        bans=tuple(bans),
        permitted=permitted,
        ban_rules=tuple(BanRule(ban, _prose_pattern(ban.phrase)) for ban in bans),
        permitted_rules=tuple(
            Rule(phrase, _prose_pattern(phrase)) for phrase in permitted
        ),
        table_lines=frozenset(range(heading + 1, end + 1)),
    )


def _spans(rules: Sequence[Rule], text: str) -> list[tuple[int, int]]:
    return [match.span() for rule in rules for match in rule.pattern.finditer(text)]


def _covered(offset: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start <= offset < end for start, end in spans)


def _mask_block_quotes(text: str) -> str:
    """Blank quoted lines, keeping offsets so line numbers still resolve."""
    return _BLOCK_QUOTE_LINE.sub(lambda match: " " * len(match.group()), text)


def scan_text(
    text: str, rules: Rules, *, inline_code: bool = False
) -> tuple[Occurrence, ...]:
    """Return every uncovered use of a ban in one joined text."""
    if inline_code:
        return _scan_code_spans(text, rules)
    text = _mask_block_quotes(text)
    covered = _spans(rules.permitted_rules, text)
    covered.extend(match.span() for match in _CODE_SPAN.finditer(text))
    found = [
        Occurrence(match.start(), match.end(), rule.ban)
        for rule in rules.ban_rules
        for match in rule.pattern.finditer(text)
        if not _covered(match.start(), covered)
    ]
    return tuple(sorted(found, key=lambda item: item.start))


def _segments(text: str) -> list[tuple[str, int, int]]:
    """Split an identifier span into lowercase words with absolute offsets."""
    segments: list[tuple[str, int, int]] = []
    for run in re.finditer(r"[A-Za-z0-9]+", text):
        word = run.group()
        cuts = [0]
        cuts.extend(boundary.start() for boundary in _CAMEL_BOUNDARY.finditer(word))
        cuts.append(len(word))
        for start, end in zip(cuts, cuts[1:]):
            segments.append(
                (word[start:end].lower(), run.start() + start, run.start() + end)
            )
    return segments


def _segment_spans(
    segments: Sequence[tuple[str, int, int]], phrase: str
) -> list[tuple[int, int]]:
    words = phrase.split()
    spans: list[tuple[int, int]] = []
    for index in range(len(segments) - len(words) + 1):
        window = segments[index : index + len(words)]
        if all(segment[0] == word for segment, word in zip(window, words)):
            spans.append((window[0][1], window[-1][2]))
    return spans


def _scan_code_spans(text: str, rules: Rules) -> tuple[Occurrence, ...]:
    found: list[Occurrence] = []
    for span in _CODE_SPAN.finditer(text):
        segments = _segments(span.group(1))
        covered = [
            item
            for rule in rules.permitted_rules
            for item in _segment_spans(segments, rule.phrase)
        ]
        offset = span.start(1)
        for ban in rules.bans:
            for start, end in _segment_spans(segments, ban.phrase):
                if _covered(start, covered):
                    continue
                found.append(Occurrence(offset + start, offset + end, ban))
    return tuple(sorted(found, key=lambda item: item.start))


def _join(parts: Sequence[str]) -> tuple[str, tuple[int, ...]]:
    starts: list[int] = []
    cursor = 0
    for part in parts:
        starts.append(cursor)
        cursor += len(part) + 1
    return " ".join(parts), tuple(starts)


def _paragraphs(lines: Sequence[str], skipped: frozenset[int]) -> tuple[Paragraph, ...]:
    """Group lines into paragraphs, table rows, and headings.

    Block quotations are skipped: they are another author's words. Each unit
    carries its source line numbers, joined text, and the offset of each line
    inside that text.
    """
    units: list[Paragraph] = []
    index = 0
    in_fence = False
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            in_fence = not in_fence
            index += 1
            continue
        if in_fence or not line.strip() or index + 1 in skipped:
            index += 1
            continue
        if line.lstrip().startswith(">"):
            index += 1
            continue
        if line.startswith("#") or line.lstrip().startswith("|"):
            units.append(Paragraph((index + 1,), line.strip(), (0,)))
            index += 1
            continue
        numbers: list[int] = []
        parts: list[str] = []
        while (
            index < len(lines)
            and lines[index].strip()
            and index + 1 not in skipped
            and not lines[index].startswith("#")
            and not lines[index].lstrip().startswith("|")
            and not lines[index].startswith("```")
        ):
            numbers.append(index + 1)
            parts.append(lines[index].strip())
            index += 1
        text, starts = _join(parts)
        units.append(Paragraph(tuple(numbers), text, starts))
    return tuple(units)


def scan_file(
    path: Path,
    rules: Rules,
    *,
    inline_code: bool = False,
    skip_lines: frozenset[int] = frozenset(),
) -> tuple[Hit, ...]:
    """Return the findings in one Markdown file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    hits: list[Hit] = []
    for unit in _paragraphs(lines, skip_lines):
        for occurrence in scan_text(unit.text, rules, inline_code=inline_code):
            line = unit.numbers[bisect.bisect_right(unit.starts, occurrence.start) - 1]
            source = lines[line - 1].strip()
            hits.append(Hit(path, line, occurrence.ban, source[:120]))
    return tuple(hits)


def scan_python(path: Path, rules: Rules) -> tuple[Hit, ...]:
    """Return the findings in one Python file's names, strings, and comments."""
    source = path.read_text(encoding="utf-8")
    hits: list[Hit] = []
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    for token in tokens:
        if token.type not in (tokenize.NAME, tokenize.STRING, tokenize.COMMENT):
            continue
        segments = _segments(token.string)
        covered = [
            item
            for rule in rules.permitted_rules
            for item in _segment_spans(segments, rule.phrase)
        ]
        for ban in rules.bans:
            for start, end in _segment_spans(segments, ban.phrase):
                if _covered(start, covered):
                    continue
                line = token.start[0] + token.string.count("\n", 0, start)
                hits.append(Hit(path, line, ban, token.line.strip()))
    return tuple(hits)


def tracked_files(repository: Path, *, code: bool) -> tuple[Path, ...]:
    """Return governed Markdown files, plus Python files with *code*."""
    result = subprocess.run(
        ("git", "ls-files", "-z"),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    paths = (Path(item) for item in result.stdout.decode().split("\0") if item)
    selected: list[Path] = []
    for path in paths:
        text = path.as_posix()
        if path.suffix == ".md":
            if text.startswith(EXCLUDED_MARKDOWN_PREFIXES):
                continue
            if not text.startswith(GOVERNED_MARKDOWN_ROOTS):
                continue
            selected.append(repository / path)
        elif code and path.suffix == ".py":
            if not text.startswith(GOVERNED_CODE_ROOTS):
                continue
            if text in EXCLUDED_CODE_PATHS:
                continue
            selected.append(repository / path)
    return tuple(selected)


def scan_paths(
    paths: Sequence[Path],
    rules: Rules,
    *,
    glossary: Path,
    inline_code: bool = False,
    code: bool = False,
) -> tuple[Hit, ...]:
    """Return findings across *paths*, dispatching by suffix."""
    hits: list[Hit] = []
    for path in paths:
        if path.suffix == ".py":
            if code:
                hits.extend(scan_python(path, rules))
            continue
        is_glossary = path.resolve() == glossary.resolve()
        skip_lines = rules.table_lines if is_glossary else frozenset()
        hits.extend(
            scan_file(path, rules, inline_code=inline_code, skip_lines=skip_lines)
        )
    return tuple(hits)


def report(hits: Sequence[Hit]) -> int:
    """Print findings and return a process-compatible exit status."""
    for hit in hits:
        print(
            f"{hit.path}:{hit.line}: don't say {hit.ban.phrase!r}; say {hit.ban.say!r}"
        )
        print(f"  {hit.text}")
    if hits:
        print(f"{len(hits)} Don't-say hit(s)")
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--glossary", type=Path, default=Path("docs/glossary.md"), help="glossary"
    )
    parser.add_argument(
        "--all-tracked",
        action="store_true",
        help="scan every governed file instead of the given paths",
    )
    parser.add_argument(
        "--inline-code",
        action="store_true",
        help="check identifiers and paths inside backticks",
    )
    parser.add_argument(
        "--code",
        action="store_true",
        help="check Python names, strings, and comments under src/ and scripts/",
    )
    parser.add_argument("paths", nargs="*", type=Path)
    arguments = parser.parse_args(argv)
    if arguments.all_tracked and arguments.paths:
        parser.error("--all-tracked cannot be combined with explicit paths")
    rules = parse_rules(arguments.glossary.read_text(encoding="utf-8"))
    if arguments.all_tracked or not arguments.paths:
        paths = tracked_files(Path.cwd(), code=arguments.code)
    else:
        paths = tuple(arguments.paths)
    hits = scan_paths(
        paths,
        rules,
        glossary=arguments.glossary,
        inline_code=arguments.inline_code,
        code=arguments.code,
    )
    return report(hits)


if __name__ == "__main__":
    raise SystemExit(main())
