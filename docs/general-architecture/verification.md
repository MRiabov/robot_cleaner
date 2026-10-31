# Verification

The CLI invocations that check a change, what each one proves, and when to run
them. The tiers themselves are in [testing](testing.md), and the CI jobs are in
[CI and CD](ci-cd.md).

## The local check

```bash
uv run --locked pre-commit run --all-files
```

It runs the formatting and lint checks, the Markdown check, the repository
checks, and the type check: vocabulary, sizes, glossary, import boundaries,
package structure, document structure, dependency extras, and owner-action
ledgers, then `pyrefly check` at its `strict` preset. The fixers run first, the
repository checks follow as one parallel job because each reads the tracked tree
and writes nothing, and the type check runs last because its findings take the
longest to read. It does not run a pytest tier: the test tiers belong to CI. It
is the check to run before every commit; the pre-commit hook runs the same gate
on staged files.

Focused tests run as:

```bash
uv run --locked --extra render pytest -q <test-file-or-node>
```

Run at most a hundred focused node ids by hand. A broader selection belongs to
CI, which owns the complete general and environment-generation tiers.

## What each check proves

| Invocation | Proves |
| --- | --- |
| `uv run --locked ruff format --check .` | formatting |
| `uv run --locked ruff check .` | lint rules, import order, and annotation presence |
| `uv run --locked rumdl check .` | Markdown format outside `plans/` |
| `uv run --locked python scripts/development/checks/docs/check_dont_say.py --all-tracked --code --baseline scripts/development/checks/docs/dont_say_code_baseline.json` | no governed Markdown file uses an uncovered term from the Don't say table, and no Python file exceeds its allowed count of code findings; a file that improved must lower the count |
| `uv run --locked python -m scripts.development.checks.docs.check_glossary` | the Don't say table binds the glossary's own descriptions, its links resolve, and every `In code:` pointer exists |
| `uv run --locked python scripts/development/checks/folder_structure/check_import_boundaries.py` | a feature imports only `shared/`, its own epic, and another epic's modules or features its `README.md` declares; another epic's `infrastructure/` never crosses; internal imports name the module that owns the name; a simulator API is imported only by its backend, lazily |
| `uv run --locked python -m scripts.development.checks.folder_structure.check_package_layout` | architecture roots, filenames, simulator modules, and the test tree follow their ownership rules |
| `uv run --locked python scripts/development/checks/folder_structure/check_directory_fanout.py` | no directory exceeds its fan-out limit, and a grandfathered directory never grows |
| `uv run --locked python scripts/development/checks/folder_structure/check_dependency_extras.py` | the base install pulls no simulator, render, or machine-learning stack, and each heavy dependency lives in its extra |
| `uv run --locked python scripts/development/checks/docs/check_todo_ledgers.py` | the central todo README is an index with no actions; every feature ledger is indexed, and every action has three cells |
| `uv run --locked python scripts/development/checks/docs/check_docs_structure.py` | the area set, each area's documents, a feature's six documents and closed `##` sets, router reachability, and the line caps |
| `uv run --locked python scripts/development/checks/folder_structure/check_python_file_size.py --all-tracked` | no Python file over its size limit |
| `uv run --locked python scripts/development/checks/docs/check_docs_images.py --all-tracked` | no documentation image over 500 KB, and all of them under 10 MB |
| `uv run --locked python -m scripts.development.checks.run_checks` | the repository checks above, all run at once; naming one runs only it |
| `uv run --locked pre-commit run --all-files` | the fixers, then that parallel job |
| `uv run --locked --extra render pytest tests/general -n auto -q --timeout=30` | the simulator-neutral tier |
| `uv run --locked --extra render pytest tests/environment_generation -n 4 -q --timeout=30` | complete generated scenes build and validate |
| `pyrefly check` | every annotated call fits its annotation, at the `strict` preset |

`pyrefly` runs last in the quality job, so a text or size failure is reported
before a type failure.

The Don't say code half runs with a per-file ratchet. The code scan splits an
identifier into words and also reads strings and comments, so it sees permitted
compounds and prose as well as bare names; a zero count is not reachable without
renaming names the whole-name rule allows. Each file's allowed count only falls:
a finding above it fails, and a stale allowance fails until it is lowered. Code
restructure PR 12 lowered every file after the serialized names landed.

## What a check has to prove

A check earns its place when it can fail on a defect the step it guards can
produce, and when it verifies a fact the step does not already hold
([general ADR 04](ADR.md#04-a-check-has-to-be-able-to-fail)). A digest computed
once when an output file is written is that file's identity, and it is checked
at each handover: to another process, another machine, another run, or another
time. Re-deriving the same value from the same inputs in the same process is a
copy of the producer, not a check.

Reproducibility is an independent CLI invocation over the stored data: a test
proves a stored result still rebuilds, and a reader script rebuilds one on
demand. Neither is a validator inside the report data model.

A check that cannot fail is deleted rather than kept "for safety", because it
occupies the place where a real check belongs.

## Visual acceptance

A claim about what the robot does is accepted only when the owner has seen it
and either accepted it or named a correction. A green test is not that
acceptance. A test can show that a joint moved; it cannot show that the job was
done, and the owner is the only reader who can say the behaviour is right.

What is kept is a reproducible scenario, not a session someone happened to run:

- a script in `scripts/verification/<epic>/.../<feature>/` sets the case, its
  parameters, and its seed, then drives or scripts the behaviour and writes the
  output;
- the output is written to
  `artifacts/verification/<epic>/.../<feature>/<name>/`, which Git ignores: a
  recording or a frame set plus a one-screen summary of the cases, their
  parameters, and the observable each case expects;
- the cases cover the nominal behaviour and the edges that are hard to provoke
  by hand, because the scenario sets them instead of waiting for them: wind at
  the envelope, a slope at the limit, an obstruction at the clearance, a refusal
  at each reason code;
- the owner's verdict is kept with the output: accepted, or a correction that
  names the case.

The case table is the feature's `verification.md`; the run writes the same
table with its parameters and results beside the output, so a case cannot
exist only in a recording.

A feature's script pre-proves that feature in isolation. The composed behaviour
— drive, then clean, then leave — is judged on the whole job, and the
composition is fixed when a real failure shows what it needs rather than planned
case by case in advance.

Driving exists today as `scripts/robot/drive_genesis_robot.py`, with
`capture_keyboard_evidence.py` for the OS-level input capture and
`render_stability_review.py` for a pose set. They are the precedent for the
entry points: interactive control, a captured recording, and an owner review.
They are also the frozen Genesis reference, so a case is re-proven on the P0
backend when the backend-neutral entry point lands
([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)),
and that entry point lives at the feature path under `scripts/verification/`.

## What a local pass does not mean

- It does not mean the change is correct. A focused test proves its assertion
  and nothing else.
- It does not replace CI. Canonical CI is the merge authority, and it runs the
  complete tiers.
- It does not approve a result. A policy qualification result is produced by a
  policy qualification run and read against
  [the product requirements](../prd.md#acceptance), never by CI. Verification
  accepts one change and produces a verdict; evaluation measures one candidate
  over a frozen policy qualification suite and publishes a rate, so the
  instrument and the results it stores belong to the
  [evaluation epic](../evaluation/README.md).

## Reporting a measurement

When a change alters scene build, entity creation, solver participation, or a
step-time budget, report the measurement with the change: scene setup and build
time, total duration, peak memory, the machine, the seed, and the scenario
parameters. A number without its conditions cannot be compared with the next
one.
