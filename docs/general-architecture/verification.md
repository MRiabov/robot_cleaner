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

Reproducibility is an independent command over the stored data: a test proves
a stored result still rebuilds, and a reader command rebuilds one on demand.
Neither is a validator inside the report model.

A check that cannot fail is deleted rather than kept "for safety", because it
occupies the place where a real check belongs.

## Visual acceptance

A claim about what the robot does is accepted only when the owner has seen it
and either accepted it or named a correction. A green test is not that
acceptance. A test can show that a joint moved; it cannot show that the job was
done, and the owner is the only reader who can say the behaviour is right.

The evidence is a reproducible scenario, not a session someone happened to run:

- a script in `scripts/verification/<epic>/.../<feature>/` sets the case, its
  parameters, and its seed, then drives or scripts the behaviour and writes the
  artifact;
- the artifact is written to
  `artifacts/verification/<epic>/.../<feature>/<name>/`, which Git ignores: a
  recording or a frame set plus a one-screen summary of the cases, their
  parameters, and the observable each case expects;
- the cases cover the nominal behaviour and the edges that are hard to provoke
  by hand, because the scenario sets them instead of waiting for them: wind at
  the envelope, a slope at the limit, an obstruction at the clearance, a refusal
  at each reason code;
- the owner's verdict is kept with the artifact: accepted, or a correction that
  names the case.

The case table is the feature's `verification.md`; the run writes the same
table with its parameters and results beside the artifact, so a case cannot
exist only in a recording.

A feature's script pre-proves that feature in isolation. The composed behaviour
— drive, then clean, then leave — is judged on the whole job, and the
composition is fixed when a real failure shows what it needs rather than planned
case by case in advance.

Driving exists today as `scripts/robot/drive_genesis_robot.py`, with
`capture_keyboard_evidence.py` for the OS-level evidence and
`render_stability_review.py` for a pose set. They are the precedent for the
entry points: interactive control, a captured artifact, and an owner review.
They are also the frozen Genesis reference, so a case is re-proven on the P0
backend when the backend-neutral entry point lands
([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)),
and that entry point lives at the feature path under `scripts/verification/`.

## What a local pass does not mean

- It does not mean the change is correct. A focused test proves its assertion
  and nothing else.
- It does not replace CI. Canonical CI is the merge authority, and it runs the
  complete tiers.
- It does not approve a result. A qualification result is produced by a
  qualification run and read against
  [the product requirements](../prd.md#acceptance), never by CI. Verification
  accepts one change and produces a verdict; evaluation measures one candidate
  over a frozen suite and publishes a rate, so the instrument and its stored
  results belong to [the evaluation epic](../evaluation/README.md).

## Reporting a measurement

When a change alters scene build, entity creation, solver participation, or a
step-time budget, report the measurement with the change: scene setup and build
time, total duration, peak memory, the machine, the seed, and the scenario
parameters. A number without its conditions cannot be compared with the next
one.
