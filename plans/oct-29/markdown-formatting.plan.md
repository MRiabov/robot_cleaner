# Markdown formatting plan

PRs 1-2. This makes Markdown a gated surface the way Python already is. It
implements the last bullet of docs-cutover PR 5 and is sequenced after it; the
tree it formats is owned by [docs-cutover.plan.md](docs-cutover.plan.md).

Status (2026-10-29): not started, and deliberately not started yet. Nothing in
the repository formats or lints Markdown: no formatter, no lint rule, no gate,
and no line-width rule. 123 tracked files are in scope and the one-time pass
rewrites 109 of them, so it is the last writer to the tree rather than the
first.

Context and decisions:
- [Software stack](../../docs/software/stack.md) - owns the tool choice. Its
  formatting section already forbids another linter "without a demonstrated
  gap"; Markdown is that gap, so this is an amendment there, not an ADR.
- [Docs cutover PR 5](docs-cutover.plan.md) - the commitment this implements:
  "Markdown lint and format, with `plans/` excluded", enforced as a general-tier
  test.
- [Developer loop PR 1 and PR 2](developer-loop.plan.md) - `docs/` is already
  excluded from Ruff because it formats Python fences inside Markdown, and the
  Justfile is deleted, so every command here is `uv run --locked ...`.

## Measured context

Against `f2848e0e`, these numbers fix the decisions and are not re-litigated:

| | measured |
| --- | --- |
| in-scope files | 123 - 118 under `docs/`, plus `AGENTS.md`, `README.md`, `tests/README.md`, `assets/environment/window-soiling/README.md`, `.github/pull_request_template.md` |
| excluded files | 5 - everything under `plans/` |
| prose lines outside fences and tables | 30,151; p50 67, p75 77, p90 79, p95 82 characters |
| lines over 80 | 1,778 - 814 table rows, 86 with an unbreakable token (link, path, digest), 7 indented code, 2 headings, the rest wrappable prose |
| violations under the candidate config | 1,780 in 109 files: MD013 1,720, MD064 30, MD032 13, MD051 4, MD018 4, MD076 2, MD036 2, MD041 1, MD034 1, MD022 1, MD012 1, MD057 1 |
| `rumdl fmt` | fixes 1,757 in 344 ms; +5,035/-1,897 lines over 109 files |
| residual after `fmt` | 23, of which 9 point into `docs/development/` and disappear with cutover PR 4 |

The tree is already authored for 80 columns: p90 is 79, and only 5.9% of prose
lines exceed 80. Wrapping at 80 is a cleanup, not a re-layout.

## Decisions

1. **rumdl, pinned exactly** (`rumdl==0.2.78` in the `dev` group). It ships
   wheels for `manylinux_2_28` x86_64/aarch64, musllinux, macOS x86_64/arm64 and
   win_amd64, so it installs through `uv sync --locked` like Ruff and needs no
   tool outside `uv run`. Rejected: `mdformat` (Python-native and therefore the
   friction-free option, but it is a formatter only - no rule set, so the 60
   structural violations stay unowned); `prettier` and `markdownlint-cli2`
   (node toolchains for a Python repository); `pandoc` (re-serializes, does not
   lint).
2. **80 columns**, matching p90 = 79. 100 or 120 would leave 1,000+ lines
   unfixed and reintroduce the drift this replaces.
3. **Greedy reflow** (`reflow-mode = "default"`), not `sentence-per-line`. SemBr
   produces one-sentence diffs but explicitly stops enforcing a width, which is
   the property being bought. The cost is paragraph-level churn; it is paid once
   and reviewable through `git diff --word-diff`.
4. **Tables and fenced blocks are exempt** (`tables = false`,
   `code-blocks = false`). 1,255 table rows exist and a reflow that touches a
   table corrupts it; alignment is MD060 and is deferred. Fence content is other
   tools' business, and Ruff is deliberately out of `docs/`.
5. **Headings are checked and never wrapped.** A wrapped heading is not a
   heading, so the 2 over-long headings get shortened instead.
6. **MD051 and MD057 are disabled.** Internal link resolution is docs-check's
   rule (cutover PR 5: "every internal link resolves"). Two gates over one rule
   is the duplication this repository is removing. The 5 broken links found by
   the dry run are therefore docs-check's to report.
7. **The gate is a general-tier test, not a hook and not a CI step.** Cutover
   PR 5 says the gate is a test and there is no second hook; after developer-loop
   PR 1 the pre-commit `pytest` hook runs the general tier, so one test covers
   pre-commit and CI. Cost: no auto-fix on commit - `uv run --locked rumdl fmt .`
   is the authoring command, documented in `docs-conventions.md`.
8. **Configuration lives in `pyproject.toml`** as `[tool.rumdl]`, because
   `stack.md` makes `pyproject.toml` the canonical tool configuration. Verified:
   rumdl discovers it with no `--config` flag.

## Hazards the dry run found

These are the reason the reformat is a separate, verified commit and not a blind
`fmt`:

| hazard | evidence | mitigation and check |
| --- | --- | --- |
| A link split across lines whose continuation begins with `#` is read as an ATX heading. MD018 inserts a space, a phantom heading appears, and every later heading in the file is demoted one level. | 4 lines in 2 files: `docs/software/simulation/architecture.md:1129,1131` and `docs/research/procedural-environments/genesis-visual-only-context.md:10,15`. Reproduced in isolation; joining the 4 lines makes the post-`fmt` heading set identical to `HEAD`. | Join the 4 links before `fmt`. Acceptance compares heading sets, and rejects any `^[+-]#{1,6} ` line in the reformat commit. |
| Metadata runs (`Status:`/`Date:`/`Owner:` ...) are one Markdown paragraph, so reflow merges them. | 76 runs in 73 files. 73 already render as one run-on paragraph on GitHub, so the merge is source-only. 3 runs use trailing-space hard breaks and would lose visible line breaks. | Accept the merge; convert the 3 hard-break runs to bullets. A durable metadata block is docs-conventions' decision, not this plan's. |
| A table or fence rewritten by a length rule. | none, given `tables = false` and `code-blocks = false`: table-row and fence-content sets are unchanged across all 109 files. | Acceptance greps the reformat commit for added/removed `|` and ```` ``` ```` lines: both must be 0. |
| Wording changes smuggled in by a formatter. | none: the token sequence is identical in 105 of 109 files; the 4 exceptions are the 2 split-link files, one bare URL wrapped in `<>`, and one blockquote whose markers multiply per wrapped line. | `git diff --word-diff=porcelain` on the reformat commit, filtered to real word changes, is empty except those 4 files. |

## PR 1 - The rule and the documents that own it

Goal: the repository states that Markdown is formatted at 80 columns and how,
before anything is reformatted.

In scope:
- `docs/software/stack.md` formatting section: rumdl as the Markdown formatter
  and linter, the exact pin, the `[tool.rumdl]` location, 80 columns, tables and
  fences exempt, `plans/` excluded, link resolution left to docs-check, and why
  code-block tools stay off (Ruff left `docs/` on purpose).
- `docs/docs-conventions.md` (created by cutover PR 2) gains the authoring rule:
  wrap at 80, run `uv run --locked rumdl fmt .`, never split a link across
  lines, never write a heading that needs wrapping, keep metadata runs out of
  reach of reflow, and `plans/` is excluded because plans are deleted.
- `docs/software/quality-standards.md` gains the gate command next to the Ruff
  commands - `uv run --locked rumdl check .` - and names the test that runs it.

Out of scope: the dependency, the config, the test, and any reformatting.

Acceptance:
- `rg -n 'rumdl' docs/software/stack.md docs/docs-conventions.md docs/software/quality-standards.md`
  finds the pin, the width, and the gate command in each owning document.
- No `just` command is added: the Justfile is deleted by developer-loop PR 2.
- No code or configuration changes, so the branch is green by construction.

## PR 2 - The tool, the gate, and the one-time reflow

Goal: `uv run --locked rumdl check .` exits 0 on a tree that is formatted at 80
columns, and stays 0 because the general tier runs it.

In scope, tooling commit:
- `rumdl==0.2.78` in the `dev` dependency group, `uv.lock` updated.
- `[tool.rumdl]` in `pyproject.toml`: `[global] exclude = ["plans/**"]` and
  `disable = ["MD051", "MD057"]`; `[MD013] line-length = 80`, `reflow = true`,
  `code-blocks = false`, `tables = false`, `headings = true`.
- `tests/general/tooling/test_markdown_format.py`: resolves the binary beside
  `sys.executable`, runs `rumdl check .` from the repository root, asserts exit
  0, and fails with the reported violations in the message. It is a gate, not a
  wrapper, and it costs 0.35 s against a 30 s tier budget.

In scope, reformat commit - mechanical, in this order:
- Join the 4 split links, so MD018 never fires.
- Convert the 3 metadata runs that use hard line breaks to bullets.
- Add the missing blank line before the `8.` onward principles list in
  `docs/software/robot-policy/architecture.md`; it clears 11 MD032 violations
  and is one line. Renumbering the list is content work and stays out.
- Convert the 2 emphasis-as-heading lines in
  `docs/decisions/0018-mujoco-simulation-backend.md` to real headings.
- Add `<!-- rumdl-disable-file MD041 -->` to
  `.github/pull_request_template.md`: a PR body must not open with an H1, and
  the comment is invisible once rendered.
- `uv run --locked rumdl fmt .` and commit the 109-file result on its own.

Out of scope:
- Code-block tools (Ruff over Python fences). Trigger: someone wants it back.
- MD060 table alignment, and any table reformatting.
- `plans/`, which stays unformatted until plans stop being ephemeral.
- Sentence-per-line mode, and `AGENTS.md`'s own rewrite (cutover PR 5).

Acceptance:
- `uv run --locked rumdl check .` exits 0 with no output.
- `uv run --locked pytest -q tests/general/tooling/test_markdown_format.py`
  passes.
- On the reformat commit alone:
  - `git show -U0 <reformat> | rg '^[+-]#{1,6} '` - no heading lines, because the
    4 links were joined first.
  - `git show -U0 <reformat> | rg '^[+-]\|'` and `... | rg '^[+-]```'` - both
    empty: no table row and no fence content moved.
  - `git diff --word-diff=porcelain <reformat>^ <reformat> | rg '^[+-][^+-]'` -
    empty except the 4 known files (two split-link files, one bare URL, one
    blockquote).
  - `git show --stat <reformat>` - 109 files, roughly +5,035/-1,897.
- After the residual cleanup, the 14-18 remaining violations of the dry run are
  explained: 11 MD032 cleared by the blank line, 4 MD013 and 5 broken links live
  in `docs/development/` and leave with cutover PR 4, 2 MD036 and 1 MD041 fixed
  here.

## Deferred, not open

Each has a trigger, and none of them blocks the merge:

- **Code-block tools** (Ruff over Python fences). Trigger: a request to format
  Python inside Markdown again; it would re-create the exact Ruff/`docs/`
  conflict that developer-loop PR 1 removed.
- **MD060 table alignment**. Trigger: a table-readability complaint. 1,255 rows
  and one dedicated commit, not a side effect of reflow.
- **`sentence-per-line` reflow**. Trigger: evidence that paragraph churn costs
  more review time than the width rule saves.
- **`plans/` formatting**. Trigger: plans stop being deleted when they merge.
- **A markdownlint-parity check**. Not planned: rumdl's numbering already
  diverges (MD064 and MD076 are rumdl-only), so parity would be a mapping table
  nobody reads.

## Order and handoff

Merge order:

1. developer-loop PR 2 - the Justfile is gone, so every command above is
   `uv run --locked ...` and no recipe is added that would die.
2. docs-cutover PR 2 - `docs/docs-conventions.md` exists and owns the rule
   PR 1 writes into it.
3. docs-cutover PRs 4 and 5 - the tree stops moving and docs-check takes link
   resolution, which is why MD051/MD057 are disabled rather than fixed twice.
4. PR 1, then PR 2 of this plan.

PR 2 is a whole-tree writer: it must be the only branch touching Markdown when it
merges, and it rebases rather than merges if it sits. Do not start it while the
owner has uncommitted documentation work - that is the reason this plan exists
rather than a branch.

What the next agent must not break:
- The 4 joined links. A line beginning `#<number>](...` is autofixed into a
  heading and demotes every later heading in its file.
- The 3 bullets that replaced hard-break metadata runs, until docs-conventions
  defines a metadata block.
- The table and fence exemptions. Removing them turns 1,255 rows and 1,034 fence
  lines into violations with no correct autofix.
