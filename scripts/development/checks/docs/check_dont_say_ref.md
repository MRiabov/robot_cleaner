# Don't-say checker — worked examples

The ban list is the `## Don't say` table in
[`docs/glossary.md`](../../../../docs/glossary.md). This file is the pass/fail
reference for [`check_dont_say.py`](check_dont_say.py), and it is the checker's
fixture: the test under `tests/general/tooling/` runs every `fail` block and
asserts a hit, and every `pass` block and asserts none. The examples may use
the banned words because code mode reads only Python files and the prose scan
does not govern `scripts/`.

The checker reads prose, not intent. A row bans a word; the Say phrases and the
glossary's own headings cover the qualified forms. Where the table and ordinary
English disagree, the table changes or the sentence does, and this file records
which happened.

## The rules being exercised

- A ban matches every word segment: on its own, capitalised, or as an
  identifier segment. It never matches a character substring inside a segment.
- A permitted phrase covers the shorter banned word inside it. Wrapping a
  paragraph does not split the phrase. The phrase is split the way the text is,
  so `OpenUSD stage` covers both `OpenUSD stage` and `openusd_stage`.
- A symbol, attribute, keyword argument, or string literal that a library or a
  protocol declares is not the repository's vocabulary, and the scan skips it.
  The exemptions are listed once in
  [`dont_say_code_externals.json`](dont_say_code_externals.json).
- Backticked spans are code as it exists today, so prose mode skips them.
  `--inline-code` checks them as identifiers; `--code` applies the same
  segmentation to Python names, strings, and comments.
- Headings and table rows are prose. Fenced blocks are not.
- A block quotation is quoted material, so the scan leaves the quoted author's
  words alone.
- The glossary's own table is the list, so the scan skips that section.

## Whole names

```text fail
The site is fixed.
```

```text pass
The job site is fixed.
```

```text pass
The sitemap is generated.
```

## Identifiers are segmented

```text fail inline-code
`RecordStore`
```

```text pass inline-code
`JobRecordStore`
```

```text fail inline-code
`SimulatorSuite`
```

```text pass inline-code
`PolicyQualificationSuite`
```

## A phrase is split the way the text is

```text pass inline-code
`openusd_stage`
```

```text pass inline-code
`OpenUSD stage`
```

## A library's names are not ours

```text pass inline-code
`model_config`
```

```text pass inline-code
`scene.world`
```

```text fail inline-code
`scene_world`
```

## Inflections are listed, not guessed

A row bans the forms it spells. `suite` is banned; `suites` is a different
surface form, so a plural fails only when its row names it, as the `surface`
row names `surfaced` and `surfacing`.

```text fail
The suite is frozen.
```

```text pass
Two suites are frozen.
```

## Qualification is the escape

```text fail
The surface is wet.
```

```text pass
The pane surface is wet.
```

```text fail
The record is kept.
```

```text pass
The job record is kept.
```

## A wrapped paragraph is one sentence

```text pass
The job
site is fixed.
```

## Backticks name code, and code is deferred

```text pass
The frame id is `site.local`.
```

```text fail inline-code
The frame id is `site.local`.
```

```text pass inline-code
The frame id is `job_site.local`.
```

```text fail inline-code
The tier lives under `environment_generation`.
```

```text pass inline-code
The file is `sitemap.py`.
```

```text fail inline-code
The origin is `MODEL`.
```

```text pass inline-code
The origin is `model_provider`.
```

## Quoted material is not the document's vocabulary

```text pass
> "The site is fixed." — a quoted source.
```

## Headings and table rows are prose

```text fail
## Environment
```

```text fail
| Environment | Scene |
```

## The word is also a verb

The table bans the name, and a verb that shares its spelling is that word on
the page. The alignment pass either sharpens the row or the sentence takes
another verb.

```text fail
Record every call.
```

## The row that describes a class

The stage-code row prints a shape, not a phrase. It bans nothing by itself, so
the checker skips it when it builds the list.

## Running it

```console
uv run --locked python scripts/development/checks/docs/check_dont_say.py --all-tracked
uv run --locked python scripts/development/checks/docs/check_dont_say.py --all-tracked --inline-code
```

The prose scan runs in pre-commit and the CI `quality` job. Code joins it
through `--code`; the gate adds `--baseline
scripts/development/checks/docs/dont_say_code_baseline.json`, a per-file ratchet
that only falls, and `--externals
scripts/development/checks/docs/dont_say_code_externals.json`, the names and
literals a library or protocol declares. The naming sweep lowered the ratchet
from 3,077 findings to the path segments the tree still spells with a banned
word, and the ledger in `docs/todo/implementation-naming.md` carries what is
left.
