# Manual verification

What a person has to see before a behaviour is accepted, and what an automated
pass does not prove. The automated checks are in
[doc and code quality checks](doc-and-code-quality-checks.md), the tiers in
[testing](../testing.md), and the CI jobs in [CI and CD](../ci-cd.md).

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
([simulation ADR 03](../../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)),
and that entry point lives at the feature path under `scripts/verification/`.

## What an automated pass does not mean

- It does not mean the change is correct. A focused test proves its assertion
  and nothing else.
- It does not replace CI. Canonical CI is the merge authority, and it runs the
  complete tiers.
- It does not approve a result. A policy qualification result is produced by a
  policy qualification run and read against
  [the product requirements](../../prd.md#acceptance), never by CI. Verification
  accepts one change and produces a verdict; evaluation measures one candidate
  over a frozen policy qualification suite and publishes a rate, so the
  instrument and the results it stores belong to the
  [evaluation epic](../../evaluation/README.md).

## Reporting a measurement

When a change alters scene build, entity creation, solver participation, or a
step-time budget, report the measurement with the change: scene setup and build
time, total duration, peak memory, the machine, the seed, and the scenario
parameters. A number without its conditions cannot be compared with the next
one.
