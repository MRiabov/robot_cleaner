"""Report the glossary's Don't say terms in governed documents.

`docs/glossary.md` owns the list: its `## Don't say` table maps a banned bare
term to the term to use instead. This module reads that table and reports every
use that no permitted phrase covers.

The scan reads prose one paragraph at a time, so a phrase that Markdown
wrapping splits across two lines still covers its words. Backticked spans name
code as it exists today and are skipped by default; `--inline-code` and
`--code` check identifiers and paths once the code carries the glossary's
names. A block quotation is another author's words, so it is not scanned.

The prose scan runs in pre-commit and the CI `quality` job. Code joins it
through `--code`, which reads Python names, strings, and comments under `src/`
and `scripts/`. A per-file ratchet at `dont_say_code_baseline.json` holds the
findings the segment scan reports: a new finding fails, and a file that improved
must lower its limit.

The scan judges the repository's vocabulary, not a library's. A symbol or string
literal that another package or a protocol declares — `BaseModel`, `model_dump`,
`matrix_world`, the `User-Agent` header — is listed once in
`dont_say_code_externals.json` beside the source that owns it, and the scan
skips it. The list only shrinks: a name the tree stops using fails until it is
deleted, so the exemption cannot quietly grow into a second ratchet.

Standard library only, like the other checks under `scripts/development/`.
"""

from __future__ import annotations

import argparse
import bisect
import io
import json
import re
import subprocess
import tokenize
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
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
EXCLUDED_MARKDOWN_PREFIXES = (
    "plans/",
    # The paper draft carries raw source notes in HTML comments, not governed
    # prose; its shorthand is rewritten when the prose is written.
    "docs/paper/paper.md",
)
GOVERNED_CODE_ROOTS = ("src", "scripts")
CODE_BASELINE_PATH = (
    Path("scripts") / "development" / "checks" / "docs" / "dont_say_code_baseline.json"
)
CODE_EXTERNALS_PATH = (
    Path("scripts") / "development" / "checks" / "docs" / "dont_say_code_externals.json"
)
# The checker and its unit tests quote banned terms on purpose.
EXCLUDED_CODE_PATHS = ("scripts/development/checks/docs/check_dont_say.py",)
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
class Phrase:
    """One compiled phrase and the words a scan may look it up by.

    `keys` is empty when the phrase does not start with a plain word, so it
    always runs. A phrase is prose and the text it covers is split at camelCase,
    so `OpenUSD stage` is filed under both `openusd` (the snake_case spelling
    `openusd_stage`) and `open` (the camelCase spelling `OpenUSD`); `words` is
    the phrase as written, and one word may cover several text segments.
    `ban` is set for a phrase from the Don't say table.
    """

    text: str
    words: tuple[str, ...]
    pattern: re.Pattern[str]
    keys: tuple[str, ...]
    ban: Ban | None = None


@dataclass(frozen=True)
class PhraseIndex:
    """The compiled phrases, grouped by the word each one starts with.

    A paragraph runs only the phrases whose first word it contains. That is the
    whole speed of the scan: the table holds 88 bans and 188 covering phrases,
    and running every one of them over every paragraph is 1.8M `finditer` calls
    for a scan that finds 2068 uses.
    """

    by_key: dict[str, tuple[Phrase, ...]]
    always: tuple[Phrase, ...]

    def candidates(self, words: set[str]) -> tuple[Phrase, ...]:
        """Return the phrases a paragraph made of *words* could contain."""
        found = {phrase: None for word in words for phrase in self.by_key.get(word, ())}
        return self.always + tuple(found)


@dataclass(frozen=True)
class Externals:
    """Names and literals another package or protocol declares, and the scan skips.

    A name is a symbol the library exports or reserves (`model_dump`); an
    attribute is one it declares on its own objects (`scene.world`), judged only
    when it follows a dot so our own member of that spelling is still caught; a
    literal is a string it or its protocol fixes (`User-Agent`). None of them is
    the repository's to rename, so judging them would only record the library's
    vocabulary in our ratchet.
    """

    names: frozenset[str] = frozenset()
    attributes: frozenset[str] = frozenset()
    keywords: frozenset[str] = frozenset()
    literals: frozenset[str] = frozenset()

    def covers(self, text: str) -> bool:
        """Whether a whole token is one the repository does not get to name."""
        return text in self.names or _literal_value(text) in self.literals

    def covers_attribute(self, word: str) -> bool:
        """Whether *word* used after a dot is the library's member, not ours."""
        return word in self.attributes

    def covers_keyword(self, word: str) -> bool:
        """Whether *word* written as a keyword argument is the library's name."""
        return word in self.keywords


@dataclass(frozen=True)
class Rules:
    """The parsed table plus the phrases that cover a banned word."""

    bans: tuple[Ban, ...]
    permitted: tuple[str, ...]
    ban_index: PhraseIndex
    cover_index: PhraseIndex
    table_lines: frozenset[int] = frozenset()
    externals: Externals = Externals()
    # Code tokens repeat (`self`, `str`, `None`); 214k of them hold 20k distinct
    # strings, so the match is computed once per string and reused.
    code_memo: dict[tuple[str, bool, bool], tuple[tuple[int, int, Ban], ...]] = field(
        default_factory=dict, compare=False, repr=False
    )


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


def _clean(text: str) -> str:
    """Drop markup and bracket notes from a cell, keeping the words as written."""
    text = text.replace("`", "")
    text = re.sub(r"\([^)]*\)", " ", text)
    return " ".join(text.split()).strip()


def _normalise(text: str) -> str:
    return _clean(text).lower()


_STRING_PREFIX = re.compile(r"^[rRbBuUfF]{0,2}(?=[\"'])")


def _literal_value(text: str) -> str:
    """Return the content of one string token without its quotes or prefix."""
    value = _STRING_PREFIX.sub("", text.strip())
    return value.strip("\"'")


def _prose_pattern(phrase: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(word) for word in phrase.split())
    return re.compile(rf"(?<![\w-]){body}(?![\w-])", re.IGNORECASE)


_FIRST_WORD = re.compile(r"[a-z0-9]+")


def _phrase_keys(phrase: str) -> tuple[str, ...]:
    """Return the words a scan may look *phrase* up by.

    A phrase is prose, so it is written the way prose writes it: `OpenUSD
    stage` is two words. The text it covers is split at camelCase, so the same
    phrase is spelled `openusd_stage` in code and `OpenUSD stage` in a
    docstring. Filing it under both the whole first word and its camelCase
    first segment is what lets one permitted phrase cover both spellings.

    An empty tuple means the phrase does not start with a plain word, such as a
    row that begins with a backticked name, so it always runs.
    """
    segments = _segments(phrase)
    if not segments or segments[0].start != 0:
        return ()
    first = phrase.split()[0].lower()
    keys = {first, segments[0].word}
    return tuple(sorted(keys))


def _words(text: str) -> set[str]:
    """Return the lowercase words of *text*, as `_first_word` reports them."""
    return set(_FIRST_WORD.findall(text.lower()))


def _index(phrases: Sequence[tuple[str, Ban | None]]) -> PhraseIndex:
    """Compile every phrase once and group it by each key it may be found under."""
    always: list[Phrase] = []
    by_key: dict[str, list[Phrase]] = {}
    for phrase, ban in phrases:
        compiled = Phrase(
            phrase,
            tuple(word.lower() for word in phrase.split()),
            _prose_pattern(phrase),
            _phrase_keys(phrase),
            ban,
        )
        if not compiled.keys:
            always.append(compiled)
            continue
        for key in compiled.keys:
            by_key.setdefault(key, []).append(compiled)
    return PhraseIndex(
        by_key={key: tuple(items) for key, items in by_key.items()},
        always=tuple(always),
    )


def _permitted_phrases(bans: Sequence[Ban], glossary: str) -> tuple[str, ...]:
    """Return the phrases that cover a banned word, in the case they are written.

    The case is kept because a phrase is split into segments the way the text
    it covers is: `OpenUSD stage` must stay `OpenUSD` to file under `open` and
    `usd`, exactly like the code that spells it.
    """
    banned = {ban.phrase for ban in bans}
    permitted: dict[str, str] = {phrase: phrase for phrase in DENIED_CONCEPTS}
    for ban in bans:
        for part in _split_top_level(ban.say, _SEPARATORS):
            candidate = _INSTRUCTION_PREFIX.sub("", _clean(part))
            if not candidate or candidate.lower() in banned:
                continue
            if len(candidate.split()) > MAX_PERMITTED_WORDS:
                continue
            permitted.setdefault(candidate.lower(), candidate)
    for line in glossary.splitlines():
        if not line.startswith("#"):
            continue
        heading = _clean(re.sub(r"^#+\s*", "", line))
        if " " in heading:
            permitted.setdefault(heading.lower(), heading)
    return tuple(permitted[key] for key in sorted(permitted))


def parse_rules(glossary: str, externals: Externals = Externals()) -> Rules:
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
        ban_index=_index([(ban.phrase, ban) for ban in bans]),
        cover_index=_index([(phrase, None) for phrase in permitted]),
        table_lines=frozenset(range(heading + 1, end + 1)),
        externals=externals,
    )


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
    words = _words(text)
    found: list[Occurrence] = []
    for phrase in rules.ban_index.candidates(words):
        ban = phrase.ban
        assert ban is not None  # the ban index is built from the bans
        found.extend(
            Occurrence(match.start(), match.end(), ban)
            for match in phrase.pattern.finditer(text)
        )
    if not found:
        return ()
    # Only a paragraph that names a banned term pays for the covering scan.
    covered = [
        match.span()
        for phrase in rules.cover_index.candidates(words)
        for match in phrase.pattern.finditer(text)
    ]
    covered.extend(match.span() for match in _CODE_SPAN.finditer(text))
    ordered = sorted(found, key=lambda item: item.start)
    return tuple(item for item in ordered if not _covered(item.start, covered))


@dataclass(frozen=True)
class Segment:
    """One lowercase word of an identifier, with where it sits in the text."""

    word: str
    start: int
    end: int
    run: str
    attribute: bool


def _segments(text: str) -> list[Segment]:
    """Split an identifier span into lowercase words with absolute offsets.

    `run` is the dotted component the word belongs to and `attribute` says the
    component follows a dot, which is what lets a library's `scene.world` be
    exempt while a bare `world` stays judged.
    """
    segments: list[Segment] = []
    for run in re.finditer(r"[A-Za-z0-9_]+", text):
        identifier = run.group()
        attribute = run.start() > 0 and text[run.start() - 1] == "."
        for part in re.finditer(r"[A-Za-z0-9]+", identifier):
            word = part.group()
            cuts = [0]
            cuts.extend(
                job_site_edge.start()
                for job_site_edge in _CAMEL_BOUNDARY.finditer(word)
            )
            cuts.append(len(word))
            for start, end in zip(cuts, cuts[1:]):
                offset = run.start() + part.start() + start
                segments.append(
                    Segment(
                        word[start:end].lower(),
                        offset,
                        run.start() + part.start() + end,
                        identifier,
                        attribute,
                    )
                )
    return segments


def _phrase_end(words: Sequence[str], position: int, phrase: Phrase) -> int | None:
    """Return the segment index after *phrase*, or `None` if it does not match.

    One phrase word may cover several segments, because a phrase is prose while
    the text is split at camelCase: `OpenUSD` matches the segments `open` and
    `usd` joined back together, and `openusd` matches the one segment the
    snake_case spelling produces.
    """
    index = position
    for word in phrase.words:
        joined = ""
        while index < len(words):
            joined += words[index]
            index += 1
            if joined == word:
                break
            if not word.startswith(joined):
                return None
        else:
            return None
    return index


def _segment_matches(
    segments: Sequence[Segment],
    index: PhraseIndex,
    *,
    skip: frozenset[int] = frozenset(),
) -> list[tuple[int, int, Phrase]]:
    """Return the phrase spans inside one identifier's segments.

    The phrase's first word is the lookup key, so a segment costs one dict
    lookup and a walk, not a window per phrase: a token used to be matched
    against all 279 phrases. A match whose every segment is in *skip* is
    dropped, which is how an external attribute is left alone.
    """
    words = tuple(segment.word for segment in segments)
    matches: dict[tuple[int, int, str], tuple[int, int, Phrase]] = {}
    for position, word in enumerate(words):
        for phrase in index.by_key.get(word, ()):
            end = _phrase_end(words, position, phrase)
            if end is None:
                continue
            if all(index_of in skip for index_of in range(position, end)):
                continue
            matches[(segments[position].start, segments[end - 1].end, phrase.text)] = (
                segments[position].start,
                segments[end - 1].end,
                phrase,
            )
    return list(matches.values())


def _code_hits(
    text: str, rules: Rules, *, leading_attribute: bool = False, keyword: bool = False
) -> tuple[tuple[int, int, Ban], ...]:
    """Return the ban spans in one code token that no permitted phrase covers.

    The result is memoized on the token string, which is what makes the code
    scan quick: the phrase table is fixed for one run, so the same identifier
    or string always answers the same.

    *leading_attribute* marks a token the source wrote after a dot, which a
    single Python name token cannot show on its own.
    """
    key = (text, leading_attribute, keyword)
    cached = rules.code_memo.get(key)
    if cached is not None:
        return cached
    if rules.externals.covers(text):
        rules.code_memo[key] = ()
        return ()
    segments = _segments(text)
    leading_run = segments[0].run if leading_attribute and segments else None
    keyword_run = segments[0].run if keyword and segments else None
    external = frozenset(
        position
        for position, segment in enumerate(segments)
        if (
            (segment.attribute or segment.run == leading_run)
            and rules.externals.covers_attribute(segment.run)
        )
        or (segment.run == keyword_run and rules.externals.covers_keyword(segment.run))
    )
    covered = [
        (start, end) for start, end, _ in _segment_matches(segments, rules.cover_index)
    ]
    uncovered: list[tuple[int, int, Ban]] = []
    for start, end, phrase in _segment_matches(
        segments, rules.ban_index, skip=external
    ):
        ban = phrase.ban
        assert ban is not None  # the ban index is built from the bans
        if not _covered(start, covered):
            uncovered.append((start, end, ban))
    result = tuple(uncovered)
    rules.code_memo[key] = result
    return result


def _scan_code_spans(text: str, rules: Rules) -> tuple[Occurrence, ...]:
    found: list[Occurrence] = []
    for span in _CODE_SPAN.finditer(text):
        offset = span.start(1)
        for start, end, ban in _code_hits(span.group(1), rules):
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
    """Return the findings in one Python file's names, strings, and comments.

    `FSTRING_MIDDLE` is the literal text between an f-string's braces. Since
    3.12 the tokenizer reports it apart from `STRING`, so a scan that read only
    `STRING` never saw `f"curtain-state:{state}"` — the constant was renamed at
    its reader and left behind at its writer.
    """
    source = path.read_text(encoding="utf-8")
    hits: list[Hit] = []
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    previous: tokenize.TokenInfo | None = None
    depth = 0
    for index, token in enumerate(tokens):
        attribute = (
            previous is not None
            and previous.type == tokenize.OP
            and previous.string == "."
        )
        keyword = depth > 0 and _assigned(tokens, index)
        if token.type in (
            tokenize.NAME,
            tokenize.STRING,
            tokenize.FSTRING_MIDDLE,
            tokenize.COMMENT,
        ):
            for start, _, ban in _code_hits(
                token.string, rules, leading_attribute=attribute, keyword=keyword
            ):
                line = token.start[0] + token.string.count("\n", 0, start)
                hits.append(Hit(path, line, ban, token.line.strip()))
        if token.type == tokenize.OP and token.string in "([{":
            depth += 1
        elif token.type == tokenize.OP and token.string in ")]}":
            depth = max(0, depth - 1)
        if token.type not in (
            tokenize.COMMENT,
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.ENCODING,
            tokenize.ENDMARKER,
        ):
            previous = token
    return tuple(hits)


def _assigned(tokens: Sequence[tokenize.TokenInfo], index: int) -> bool:
    """Whether the name at *index* is written as `name=value` inside a call."""
    for token in tokens[index + 1 :]:
        if token.type in (
            tokenize.COMMENT,
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
        ):
            continue
        return token.type == tokenize.OP and token.string == "="
    return False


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


def code_limits(hits: Sequence[Hit], root: Path) -> dict[str, int]:
    """Return the number of code findings in each repository-relative file."""
    return dict(
        sorted(
            Counter(
                hit.path.resolve().relative_to(root.resolve()).as_posix()
                for hit in hits
            ).items()
        )
    )


def load_code_baseline(path: Path) -> dict[str, int]:
    """Read a code-scan ratchet: the most findings each file may carry."""
    document = json.loads(path.read_text(encoding="utf-8"))
    return {str(name): int(limit) for name, limit in document["limits"].items()}


def load_externals(path: Path) -> Externals:
    """Read the names, attributes, and literals a library or protocol declares."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if int(document["schema_version"]) != 1:
        raise ValueError(f"{path}: unsupported schema_version")
    names: set[str] = set()
    attributes: set[str] = set()
    keywords: set[str] = set()
    for source, group in document["sources"].items():
        if not str(group.get("reason", "")).strip():
            raise ValueError(f"{path}: source {source!r} has no reason")
        for field_name, collected in (
            ("names", names),
            ("attributes", attributes),
            ("keywords", keywords),
        ):
            for name in group.get(field_name, ()):
                if not name:
                    raise ValueError(
                        f"{path}: source {source!r} lists an empty {field_name[:-1]}"
                    )
                if name in names or name in attributes or name in keywords:
                    raise ValueError(f"{path}: {name!r} is listed twice")
                collected.add(name)
    literals: set[str] = set()
    for owner, group in document["literals"].items():
        if not str(group.get("reason", "")).strip():
            raise ValueError(f"{path}: literal group {owner!r} has no reason")
        if not str(group.get("owner", "")).strip():
            raise ValueError(f"{path}: literal group {owner!r} names no owner")
        for literal in group["values"]:
            if not literal:
                raise ValueError(
                    f"{path}: literal group {owner!r} lists an empty value"
                )
            if literal in literals:
                raise ValueError(f"{path}: literal {literal!r} is listed twice")
            literals.add(literal)
    return Externals(
        names=frozenset(names),
        attributes=frozenset(attributes),
        keywords=frozenset(keywords),
        literals=frozenset(literals),
    )


def baseline_document(limits: Mapping[str, int]) -> str:
    """Render *limits* as the ratchet file the check reads."""
    return json.dumps(
        {"schema_version": 1, "limits": dict(sorted(limits.items()))},
        indent=2,
        sort_keys=True,
    )


def baseline_problems(
    limits: Mapping[str, int], baseline: Mapping[str, int]
) -> list[str]:
    """Report growth above a recorded limit, and limits that can now shrink."""
    problems: list[str] = []
    for name, count in sorted(limits.items()):
        allowed = baseline.get(name)
        if allowed is None:
            problems.append(f"{name}: {count} finding(s) with no baseline entry")
        elif count > allowed:
            problems.append(f"{name}: {count} findings, baseline allows {allowed}")
    for name, allowed in sorted(baseline.items()):
        remaining = limits.get(name, 0)
        if remaining < allowed:
            problems.append(
                f"{name}: baseline allows {allowed}, only {remaining} remain; lower it"
            )
    return problems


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
    parser.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="ratchet: the most code findings each file may still carry",
    )
    parser.add_argument(
        "--externals",
        type=Path,
        default=CODE_EXTERNALS_PATH,
        help="names and literals that another package or protocol declares",
    )
    parser.add_argument(
        "--print-baseline",
        action="store_true",
        help="print the current code findings as a ratchet and exit",
    )
    parser.add_argument("paths", nargs="*", type=Path)
    arguments = parser.parse_args(argv)
    if arguments.all_tracked and arguments.paths:
        parser.error("--all-tracked cannot be combined with explicit paths")
    if (arguments.baseline or arguments.print_baseline) and not arguments.code:
        parser.error("--baseline and --print-baseline need --code")
    rules = parse_rules(
        arguments.glossary.read_text(encoding="utf-8"),
        load_externals(arguments.externals),
    )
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
    if arguments.code and arguments.print_baseline:
        print(baseline_document(code_limits(hits, Path.cwd())))
        return 0
    if arguments.code and arguments.baseline is not None:
        limits = code_limits(hits, Path.cwd())
        problems = baseline_problems(limits, load_code_baseline(arguments.baseline))
        if not problems:
            return 0
        for problem in problems:
            print(f"ERROR: {problem}")
        return 1
    return report(hits)


if __name__ == "__main__":
    raise SystemExit(main())
