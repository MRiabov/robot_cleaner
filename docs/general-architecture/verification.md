# Verification

The commands that check a change, what each one proves, and when to run it. The
tiers themselves are in [testing](testing.md), and the CI jobs are in
[CI and CD](ci-cd.md).

## The local check

```bash
just check
```

It runs the formatting check, the linter, and the Markdown check. It takes
seconds, and it is the check to run before every commit. The pre-commit hook
runs the same tools on staged files.

Focused tests run as:

```bash
uv run --locked --extra render pytest -q <test-file-or-node>
```

Run at most a hundred focused node ids by hand. A broader selection belongs to
CI, which owns the complete general and environment-generation tiers.

## What each check proves

| Recipe | Proves |
| --- | --- |
| `just lint` | formatting, lint rules, import order, annotation presence, and Markdown format |
| `just file-size` | no Python file over its size limit |
| `just image-size` | no documentation image over 500 KB, and all of them under 10 MB |
| `just check` | the three checks above that take seconds |
| `just test-general` | the simulator-neutral tier |
| `just test-environment-generation` | complete generated scenes build and validate |
| `just ci` | every tier the repository has implemented |
| `pytest tests/general/tooling/test_glossary.py` | the Don't say table binds the glossary's own descriptions, its links resolve, and every `In code:` pointer exists |
| `pyrefly check` | every annotated call fits its annotation, at the `strict` preset |

`pyrefly` runs last in the quality job, so a text or size failure is reported
before a type failure.

## What a check has to prove

A check earns its place when it can fail on a defect the pipeline can produce,
and when it verifies a fact the step does not already hold
([general ADR 04](ADR.md#04-a-check-has-to-be-able-to-fail)). A digest computed
once when an artifact is written is that artifact's identity, and it is checked
where the artifact crosses a process, a machine, a run, or a time boundary.
Re-deriving the same value from the same inputs in the same process is a copy of
the producer, not a check.

Reproducibility is an independent command over the stored records: a test proves
a stored record still rebuilds, and a reader command rebuilds one on demand.
Neither is a validator inside the report model.

A check that cannot fail is deleted rather than kept "for safety", because it
occupies the place where a real check belongs.

## What a local pass does not mean

- It does not mean the change is correct. A focused test proves its assertion
  and nothing else.
- It does not replace CI. Canonical CI is the merge authority, and it runs the
  complete tiers.
- It does not approve a result. A qualification result is produced by a
  qualification run and read against
  [the product requirements](../prd.md#acceptance), never by CI.

## Reporting a measurement

When a change alters scene build, entity creation, solver participation, or a
step-time budget, report the measurement with the change: scene setup and build
time, total duration, peak memory, the machine, the seed, and the scenario
parameters. A number without its conditions cannot be compared with the next
one.
