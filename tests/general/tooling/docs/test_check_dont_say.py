"""The Don't-say checker's parser, coverage rules, and worked examples."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.development.checks.docs.check_dont_say import (
    Phrase,
    PhraseIndex,
    Rules,
    _words,
    main,
    parse_rules,
    scan_file,
    scan_python,
    scan_text,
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
    return parse_rules(GLOSSARY.read_text(encoding="utf-8"))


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
    grouped = tuple(
        phrase for items in index.by_first_word.values() for phrase in items
    )
    return index.always + grouped


def test_every_phrase_is_indexed_once_under_the_word_it_starts_with(
    fixture_rules: Rules,
) -> None:
    for index, phrases in (
        (fixture_rules.ban_index, [ban.phrase for ban in fixture_rules.bans]),
        (fixture_rules.cover_index, list(fixture_rules.permitted)),
    ):
        assert len(_indexed(index)) == len(phrases)
        assert all(phrase.first_word is None for phrase in index.always)
        for word, items in index.by_first_word.items():
            assert all(phrase.first_word == word for phrase in items)


def test_an_indexed_pattern_matches_its_own_phrase(fixture_rules: Rules) -> None:
    """The gate is sound only if a phrase's pattern starts with its first word."""
    for phrase in _indexed(fixture_rules.ban_index) + _indexed(
        fixture_rules.cover_index
    ):
        assert phrase.pattern.search(phrase.text), phrase.text
        if phrase.first_word is not None:
            assert phrase.first_word in _words(phrase.text)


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
