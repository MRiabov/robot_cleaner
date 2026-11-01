"""The Don't-say checker's parser, coverage rules, and worked examples."""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

import pytest

from scripts.development.checks.docs.check_dont_say import (
    CODE_BASELINE_PATH,
    CODE_EXTERNALS_PATH,
    Ban,
    Externals,
    Hit,
    Phrase,
    PhraseIndex,
    Rules,
    _assigned,
    _literal_value,
    _words,
    baseline_document,
    baseline_problems,
    code_limits,
    load_code_baseline,
    load_externals,
    main,
    parse_rules,
    scan_file,
    scan_paths,
    scan_python,
    scan_text,
    tracked_files,
)

REPOSITORY_ROOT = Path(__file__).parents[4]
GLOSSARY = REPOSITORY_ROOT / "docs" / "glossary.md"
REFERENCE = (
    REPOSITORY_ROOT
    / "scripts"
    / "development"
    / "checks"
    / "docs"
    / "check_dont_say_ref.md"
)
EXAMPLE = re.compile(r"```text (fail|pass)([a-z -]*)\n(.*?)\n```", re.DOTALL)

FIXTURE = """# Glossary

## Domain

### Job site

The property.

## Don't say

| Don't say | Say |
| --- | --- |
| site | job site |
| record / log | name the kind: job record |
| surface (in prompts) | interface |
| a bare stage code (`O3`) | the capability name |
"""


def examples() -> list[tuple[str, str, str]]:
    return EXAMPLE.findall(REFERENCE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rules() -> Rules:
    return parse_rules(
        GLOSSARY.read_text(encoding="utf-8"),
        load_externals(REPOSITORY_ROOT / CODE_EXTERNALS_PATH),
    )


@pytest.fixture(scope="module")
def fixture_rules() -> Rules:
    return parse_rules(FIXTURE)


def test_the_reference_has_examples() -> None:
    assert len(examples()) >= 15


@pytest.mark.parametrize(("verdict", "mode", "text"), examples())
def test_reference_example(verdict: str, mode: str, text: str, rules: Rules) -> None:
    hits = scan_text(text, rules, inline_code="inline-code" in mode)
    assert (verdict == "fail") is bool(hits), (verdict, text, hits)


def test_parse_splits_synonyms_and_strips_qualifiers(fixture_rules: Rules) -> None:
    phrases = {ban.phrase for ban in fixture_rules.bans}
    assert {"site", "record", "log", "surface"} <= phrases
    assert "a bare stage code" not in phrases


def test_permitted_phrases_come_from_says_and_headings(fixture_rules: Rules) -> None:
    assert "job site" in fixture_rules.permitted
    assert "job record" in fixture_rules.permitted


def _indexed(index: PhraseIndex) -> tuple[Phrase, ...]:
    """Return every phrase once, however many lookup keys it is filed under."""
    grouped = (phrase for items in index.by_key.values() for phrase in items)
    return tuple(dict.fromkeys(index.always + tuple(grouped)))


def test_every_phrase_is_indexed_under_each_key_a_scan_looks_it_up_by(
    fixture_rules: Rules,
) -> None:
    for index, phrases in (
        (fixture_rules.ban_index, [ban.phrase for ban in fixture_rules.bans]),
        (fixture_rules.cover_index, list(fixture_rules.permitted)),
    ):
        assert len(_indexed(index)) == len(phrases)
        assert all(not phrase.keys for phrase in index.always)
        for phrase in _indexed(index):
            assert all(key in index.by_key for key in phrase.keys)
            if phrase not in index.always:
                assert phrase in {
                    item for key in phrase.keys for item in index.by_key[key]
                }


def test_an_indexed_pattern_matches_its_own_phrase(fixture_rules: Rules) -> None:
    """The gate is sound only if a phrase's pattern starts with one of its keys."""
    for phrase in _indexed(fixture_rules.ban_index) + _indexed(
        fixture_rules.cover_index
    ):
        assert phrase.pattern.search(phrase.text), phrase.text
        if phrase.keys:
            assert any(key in _words(phrase.text) for key in phrase.keys), phrase.text


def test_the_index_skips_phrases_a_paragraph_cannot_contain(
    fixture_rules: Rules,
) -> None:
    assert [phrase.text for phrase in fixture_rules.ban_index.candidates({"site"})] == [
        "site"
    ]
    assert fixture_rules.ban_index.candidates({"qualification"}) == ()


def test_the_index_sees_a_phrase_through_its_capitalised_form(
    fixture_rules: Rules,
) -> None:
    assert [item.ban.phrase for item in scan_text("Site work.", fixture_rules)] == [
        "site"
    ]


def test_scan_finds_whole_names_only(fixture_rules: Rules) -> None:
    assert scan_text("The site is fixed.", fixture_rules)
    assert scan_text("The job site is fixed.", fixture_rules) == ()
    assert scan_text("The sitemap is generated.", fixture_rules) == ()


def test_scan_reports_line_and_text(tmp_path: Path, fixture_rules: Rules) -> None:
    document = tmp_path / "doc.md"
    document.write_text("The job is ready.\n\nThe site is fixed.\n", encoding="utf-8")

    hits = scan_file(document, fixture_rules)

    assert [(hit.line, hit.ban.phrase) for hit in hits] == [(3, "site")]


def test_fenced_blocks_are_not_prose(tmp_path: Path, fixture_rules: Rules) -> None:
    document = tmp_path / "doc.md"
    document.write_text("```text\nThe site is a sample.\n```\n", encoding="utf-8")

    assert scan_file(document, fixture_rules) == ()


def test_block_quotations_are_not_prose(tmp_path: Path, fixture_rules: Rules) -> None:
    document = tmp_path / "doc.md"
    document.write_text(
        '> "The site is fixed." — a quoted source\n\nThe site is fixed.\n',
        encoding="utf-8",
    )

    hits = scan_file(document, fixture_rules)

    assert [(hit.line, hit.ban.phrase) for hit in hits] == [(3, "site")]


def test_skipped_lines_are_left_alone(tmp_path: Path, fixture_rules: Rules) -> None:
    document = tmp_path / "doc.md"
    document.write_text("| site | job site |\n", encoding="utf-8")

    assert len(scan_file(document, fixture_rules)) == 1
    assert scan_file(document, fixture_rules, skip_lines=frozenset({1})) == ()


def test_code_mode_flags_segments_and_keeps_qualified_ones(
    tmp_path: Path, fixture_rules: Rules
) -> None:
    module = tmp_path / "module.py"
    module.write_text(
        'site_local = 1\njob_site = 2\nsitemap = 3\n"""The record is kept."""\n',
        encoding="utf-8",
    )

    assert {hit.ban.phrase for hit in scan_python(module, fixture_rules)} == {
        "site",
        "record",
    }


def test_a_repeated_token_still_reports_every_occurrence(
    tmp_path: Path, fixture_rules: Rules
) -> None:
    module = tmp_path / "module.py"
    module.write_text("site = site\n", encoding="utf-8")

    assert [hit.line for hit in scan_python(module, fixture_rules)] == [1, 1]


def test_missing_heading_is_an_error() -> None:
    with pytest.raises(ValueError, match="Don't say"):
        parse_rules("# Glossary\n")


def test_missing_header_is_an_error() -> None:
    with pytest.raises(ValueError, match="header"):
        parse_rules("## Don't say\n\n| site | job site |\n")


def test_empty_table_is_an_error() -> None:
    with pytest.raises(ValueError, match="no data rows"):
        parse_rules("## Don't say\n\n| Don't say | Say |\n| --- | --- |\n")


def test_ragged_row_is_an_error() -> None:
    with pytest.raises(ValueError, match="two table cells"):
        parse_rules("## Don't say\n\n| Don't say | Say |\n| --- | --- |\n| site |\n")


def test_main_reports_a_hit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    glossary = tmp_path / "glossary.md"
    glossary.write_text(FIXTURE, encoding="utf-8")
    document = tmp_path / "doc.md"
    document.write_text("The site is fixed.\n", encoding="utf-8")

    assert main(["--glossary", str(glossary), str(document)]) == 1
    assert "don't say 'site'" in capsys.readouterr().out


def test_main_passes_a_clean_document(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    glossary = tmp_path / "glossary.md"
    glossary.write_text(FIXTURE, encoding="utf-8")
    document = tmp_path / "doc.md"
    document.write_text("The job site is fixed.\n", encoding="utf-8")

    assert main(["--glossary", str(glossary), str(document)]) == 0
    assert capsys.readouterr().out == ""


def test_a_code_baseline_round_trips_the_limits(tmp_path: Path) -> None:
    path = tmp_path / "baseline.json"
    path.write_text(baseline_document({"src/a.py": 2, "scripts/b.py": 0}), "utf-8")

    assert load_code_baseline(path) == {"src/a.py": 2, "scripts/b.py": 0}


def test_a_file_at_its_recorded_limit_passes() -> None:
    assert baseline_problems({"src/a.py": 2}, {"src/a.py": 2}) == []


def test_a_file_above_its_recorded_limit_fails() -> None:
    problems = baseline_problems({"src/a.py": 3}, {"src/a.py": 2})

    assert any("baseline allows 2" in problem for problem in problems)


def test_a_file_with_no_recorded_limit_fails() -> None:
    problems = baseline_problems({"src/a.py": 1}, {})

    assert any("no baseline entry" in problem for problem in problems)


def test_a_file_below_its_recorded_limit_must_lower_it() -> None:
    problems = baseline_problems({"src/a.py": 1}, {"src/a.py": 2})

    assert any("lower it" in problem for problem in problems)


def test_code_limits_count_each_file(tmp_path: Path) -> None:
    hits = [
        Hit(tmp_path / "src" / "a.py", 1, Ban("site", "job site"), "x"),
        Hit(tmp_path / "src" / "a.py", 2, Ban("state", "workflow state"), "y"),
        Hit(tmp_path / "scripts" / "b.py", 3, Ban("site", "job site"), "z"),
    ]

    assert code_limits(hits, tmp_path) == {"scripts/b.py": 1, "src/a.py": 2}


def test_the_checked_in_code_baseline_is_current() -> None:
    rules = parse_rules(
        GLOSSARY.read_text(encoding="utf-8"),
        load_externals(REPOSITORY_ROOT / CODE_EXTERNALS_PATH),
    )
    paths = tracked_files(REPOSITORY_ROOT, code=True)
    hits = scan_paths(paths, rules, glossary=GLOSSARY, code=True)

    assert (
        baseline_problems(
            code_limits(hits, REPOSITORY_ROOT),
            load_code_baseline(REPOSITORY_ROOT / CODE_BASELINE_PATH),
        )
        == []
    )


def test_an_external_name_is_not_judged_and_its_bare_spelling_is(
    tmp_path: Path,
) -> None:
    rules = parse_rules(
        GLOSSARY.read_text(encoding="utf-8"),
        Externals(names=frozenset({"surface"})),
    )
    module = tmp_path / "module.py"
    module.write_text("surface = 1\nwidget.surface = 2\n", encoding="utf-8")

    assert [hit.ban.phrase for hit in scan_python(module, rules)] == []


def test_an_external_attribute_is_judged_only_after_a_dot(tmp_path: Path) -> None:
    rules = parse_rules(
        GLOSSARY.read_text(encoding="utf-8"),
        Externals(attributes=frozenset({"surface"})),
    )
    module = tmp_path / "module.py"
    module.write_text("widget.surface = 1\nsurface = 2\n", encoding="utf-8")

    assert [hit.line for hit in scan_python(module, rules)] == [2]


def test_an_external_literal_is_not_judged(tmp_path: Path) -> None:
    rules = parse_rules(
        GLOSSARY.read_text(encoding="utf-8"),
        Externals(literals=frozenset({"A bare surface"})),
    )
    module = tmp_path / "module.py"
    module.write_text('caption = "A bare surface"\n', encoding="utf-8")

    assert scan_python(module, rules) == ()


def test_the_external_list_only_shrinks() -> None:
    """Every external entry must still occur, so a stale exemption is deleted."""
    externals = load_externals(REPOSITORY_ROOT / CODE_EXTERNALS_PATH)
    bare: set[str] = set()
    attributes: set[str] = set()
    keywords: set[str] = set()
    literals: set[str] = set()
    for path in tracked_files(REPOSITORY_ROOT, code=True):
        if path.suffix != ".py":
            continue
        previous: tokenize.TokenInfo | None = None
        depth = 0
        tokens = list(
            tokenize.generate_tokens(
                io.StringIO(path.read_text(encoding="utf-8")).readline
            )
        )
        for index, token in enumerate(tokens):
            after_dot = (
                previous is not None
                and previous.type == tokenize.OP
                and previous.string == "."
            )
            if token.type == tokenize.NAME:
                if after_dot:
                    attributes.add(token.string)
                elif depth > 0 and _assigned(tokens, index):
                    keywords.add(token.string)
                else:
                    bare.add(token.string)
            elif token.type in (tokenize.STRING, tokenize.FSTRING_MIDDLE):
                literals.add(_literal_value(token.string))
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

    assert sorted(externals.names - bare) == []
    assert sorted(externals.attributes - attributes) == []
    assert sorted(externals.keywords - keywords) == []
    assert sorted(externals.literals - literals) == []
