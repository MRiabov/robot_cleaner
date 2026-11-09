# Docs and code quality checks

The automated checks a change runs: the invocation that runs each one, what it
proves, and the rule that admits a check at all. What a person has to see before
a behaviour is accepted is in [manual verification](manual-verification.md). The
tiers themselves are in [testing](../testing.md), and the CI jobs are in
[CI and CD](../ci-cd.md).

## The local check

```bash
uv run --locked pre-commit run --all-files
```

It runs the formatting and lint fixers, the Markdown fixer, the repository
checks, and the type check: vocabulary, sizes, glossary, import boundaries,
package structure, document structure, dependency extras, and owner-action
ledgers, then `pyrefly check` at its `strict` preset. The fixers run first and
alone, because every later check reads the tree. The repository checks follow as
one parallel job, because each reads the tracked tree and writes nothing, and
the type check runs last because its findings take the longest to read. It does
not run a pytest tier: the test tiers belong to CI.

The `pre-commit` hook runs the same checks over the staged files on every
commit and refuses the commit on a failure, so the commit is the run; a fresh
checkout installs it once with `uv run --locked pre-commit install`. The
`--all-files` form above is the whole-tree run, for files that changed outside
a commit.

Focused tests run as:

```bash
uv run --locked --extra render pytest -q <test-file-or-node>
```

Run at most a hundred focused node ids by hand. A broader selection belongs to
CI, which owns the complete general and environment-generation tiers.

## What each check proves

A rule that is not checked is a preference. These checks exist or are added with
the tree; until a check lands, the rule is enforced by review, and the check is
added with the rule rather than after it.

**Documentation.**

| Invocation | Proves |
| --- | --- |
| `uv run --locked rumdl check .` | Markdown outside `plans/` passes `rumdl check` at 80 columns, and every relative link and heading anchor resolves |
| `uv run --locked python scripts/development/checks/docs/check_dont_say.py --all-tracked --code --baseline scripts/development/checks/docs/dont_say_code_baseline.json` | no governed Markdown file uses an uncovered term from the Don't say table, and no Python file exceeds its allowed count of code findings; a file that improved must lower the count |
| `uv run --locked python -m scripts.development.checks.docs.check_glossary` | the Don't say table binds the glossary's own descriptions, its links resolve, and every `In code:` pointer exists |
| `uv run --locked python scripts/development/checks/docs/check_todo_ledgers.py` | the central todo README is an index with no actions; every feature ledger is indexed, and every action has three cells |
| `uv run --locked python scripts/development/checks/docs/check_docs_structure.py` | the documented area set, each area's `README.md` and `ADR.md`, a feature's six documents and their closed `##` sets, router reachability, and the line caps |
| `uv run --locked python scripts/development/checks/docs/check_docs_images.py --all-tracked` | a tracked image under `docs/` stays under 500 KB, and all of them together under 10 MB |

The Don't say code half runs with a per-file ratchet. The code scan splits an
identifier into words, matches every segment, and also reads strings and
comments. A permitted phrase covers a compound only when its words cover the
compound's segments, and the phrase is split the way the text is, so
`OpenUSD stage` covers `openusd_stage` as well as its own spelling. The phrases
are indexed by their first word and a token's answer is memoized: the segment
rule adds no phrase-by-segment product.

The scan judges the repository's vocabulary, not a library's. A symbol, an
attribute, a keyword argument, or a string literal that another package or a
protocol declares — `model_config`, `model_dump`, `scene.world`,
`User-Agent` — is listed once in
`scripts/development/checks/docs/dont_say_code_externals.json` beside the
source that owns it, and the scan skips it. The list only shrinks: a name the
tree stops using fails the check until its entry is deleted, so the exemption
cannot become a second ratchet.

Each file's allowed count only falls: a finding above it fails, and a stale
allowance fails until it is lowered. The naming sweep recorded in
[the naming ledger](../../todo/implementation-naming.md)
lowered the ratchet from 3,077 findings to 28, and removing `config` from the
table left 10; every remaining finding is a path segment the tree still spells
with a banned word.

**Code and repository.**

| Invocation | Proves |
| --- | --- |
| `uv run --locked ruff format --check .` | formatting |
| `uv run --locked ruff check .` | lint rules, import order, and annotation presence |
| `uv run --locked pyrefly check` | every annotated call fits its annotation, at the `strict` preset; the legacy Genesis adapter and the OpenUSD exporter are exempt by name |
| `uv run --locked python scripts/development/checks/folder_structure/check_import_boundaries.py` | a feature imports only `shared/`, its own epic, and another epic's modules or features its `README.md` declares; another epic's `infrastructure/` never crosses; internal imports name the module that owns the name; a simulator API is imported only by its backend, lazily |
| `uv run --locked python -m scripts.development.checks.folder_structure.check_package_layout` | architecture roots, filenames, simulator modules, and the test tree follow their ownership rules |
| `uv run --locked python scripts/development/checks/folder_structure/check_dependency_extras.py` | the base install pulls no simulator, render, or machine-learning stack, and each heavy dependency lives in its extra |
| `uv run --locked python scripts/development/checks/folder_structure/check_directory_fanout.py` | no directory exceeds its fan-out limit, and a grandfathered directory never grows |
| `uv run --locked python scripts/development/checks/folder_structure/check_python_file_size.py --all-tracked` | no Python file over its size limit |

`pyrefly` runs last in the local gate and in the CI `quality` job, so a text or
size failure is reported before a type failure.

**The gate and the test tiers.**

| Invocation | Proves |
| --- | --- |
| `uv run --locked python -m scripts.development.checks.run_checks` | the repository checks above, all run at once; naming one runs only it |
| `uv run --locked pre-commit run --all-files` | the fixers, the parallel repository checks, then the type check |
| `uv run --locked --extra render pytest tests/general -n auto -q --timeout=30` | the simulator-neutral tier |
| `uv run --locked --extra render pytest tests/environment_generation -n 4 -q --timeout=30` | complete generated scenes build and validate |

## How the checks are organized

The pre-commit gate runs the repository checks as one job:
`scripts/development/checks/run_checks.py` holds the list and starts every check
at once, because each reads the tracked tree and writes nothing. `pytest` is not
part of that gate; the test tiers are CI's.

A check is a test, a linter, or a script under `scripts/development/` that
pre-commit, CI, or a documented local invocation runs. It is not part of the
product CLI: the CLI is a feature of the product, and a documentation rule is
not.

The checks are grouped by subject, and the fan-out limit keeps the grouping
real: `checks/docs/` holds the ones that read `docs/`, and
`checks/folder_structure/` the ones that hold the tracked tree's grouping,
imports, dependencies, file sizes, and the fan-out limit itself. A check that
reads only its own input stays at the root.

An allowlist (`leftover_*.py`) keeps the check green on the older tree and may
only shrink. A new gap fails immediately. A stale entry fails with "leftover X
is gone; remove it", and an entry for something that does not exist fails too.

## What a check has to prove

A check earns its place when it can fail on a defect the step it guards can
produce, and when it verifies a fact the step does not already hold
([general ADR 04](../ADR.md#04-a-check-has-to-be-able-to-fail)). A digest
computed once when an output file is written is that file's identity, and it is
checked at each handover: to another process, another machine, another run, or
another time. Re-deriving the same value from the same inputs in the same
process is a copy of the producer, not a check.

Reproducibility is an independent CLI invocation over the stored data: a test
proves a stored result still rebuilds, and a reader script rebuilds one on
demand. Neither is a validator inside the report data model.

A check that cannot fail is deleted rather than kept "for safety", because it
occupies the place where a real check belongs.
