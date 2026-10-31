# Model-program input audit, 2026-10-30

## Question

Can the data that the four real-weights probes would read carry the claim each
probe is meant to make? The four are image-space perception, learned 3D
placement, slow reasoning over the job, and fast embodied action for navigation
and for alignment and cleaning supervision.

## Hypothesis

Before this audit, the assumption was that the scene and policy-observation work
already merged could supply a usable probe sample: a validated scene, a policy
observation, a training pair and an evaluator record held apart, and a
replayable episode. The audit was expected to accept some probes and refuse the
rest.

## Method

The audit is per consumer. It reads a source catalogue and a probe programme,
both checked in, and reports one result per required input role and per required
condition. A role supplied by another sample or another view does not fill a
gap. A source that exists only as an implementation, a fixture, or an unaccepted
generator run does not count as accepted supply.

The probe programme requires these conditions:

- image-space perception: `visible`, `occluded`;
- learned 3D placement: `multi-view`, `partial-depth`;
- slow reasoning: `normal`, `ambiguity`, `recovery`;
- fast embodied action: `navigation`, `alignment-cleaning`, `safe-rejection`.

## Configuration

- Source catalogue: `tests/fixtures/m10/dqa10-current-source-catalog.json`.
- Probe programme: `tests/fixtures/m10/dqa10-current-probe-program.json`.
- Audit schema revision `m10-dqa10-v1`, run in acceptance mode.
- Machine: an Ubuntu Linux x86-64 developer workstation. The audit is CPU only,
  reads checked-in fixtures, and runs no inference.
- Package set: the locked set from `uv.lock`.

## Invocation

```bash
uv run --locked python scripts/qualification/audit_probe_data.py \
  --sources tests/fixtures/m10/dqa10-current-source-catalog.json \
  --program tests/fixtures/m10/dqa10-current-probe-program.json \
  --output /tmp/dqa10-rerun.json --acceptance
```

The invocation exits `1` and prints
`passes=false digest=e6028b71534049b5de0d167f5bc9302710b1d78ee8da66f7ecf2e3e8e3f6b80e`.
The output is the checked-in report
`tests/fixtures/m10/dqa10-current-audit-report.json`, reproduced byte for byte.

## Outcome

The audit fails with 24 findings.

| Finding | Count | Earliest owner |
| --- | --- | --- |
| `SOURCE_MISSING` | 14 | The policy-observation, training-truth, scene-set, and episode-capture sources |
| `DIVERSITY_INADEQUATE` | 10 | The probe programme itself, until the sources exist |

The 14 source findings split as four for the policy-observation source, four for
the training-truth source, four for the scene-set reservation, and two for the
episode-capture source. The 10 condition findings are one per required condition
listed above.

No probe has a complete sample: every requirement row carries an empty
complete-sample list, and each of the four rows reports both `SOURCE_MISSING`
and `DIVERSITY_INADEQUATE`. The programme digest is
`6c96664ec848bd613e68fcacd119b583acfa0dda975374cbe7744d00e67842b2` and the
source catalogue digest is
`29ab341e33f2dd853812cc03ca40563c1a5145fb83b49ea5d1f18a842baf4112`.

The older pane-selection work from the unmerged integration branch was audited
and excluded, with six reasons recorded: fixture image bytes only, no
policy-observation or calibration identity, no real-model result, no multi-probe
sample set, record-reader separation that is unproven, and fixture-only truth.
Its interface ideas may be migrated; its fixtures cannot make this audit pass.

## Failures and limits

This experiment record measures the supply, not a model-backed capability. It
shows that the current scene and policy-observation work cannot yet carry a
probe claim, and it says which source has to change. It says nothing about
detector accuracy, placement error, reasoning quality, or action quality, and it
cannot be cited for any of them.

The audit reads a checked-in catalogue, so it measures the supply as recorded at
this revision. A source that improves without a new catalogue entry keeps
failing until the catalogue and the programme are updated and the audit is
rerun.

## Records

- `tests/fixtures/m10/dqa10-current-audit-report.json` — the audit result.
- `tests/fixtures/m10/dqa10-current-source-catalog.json` — the audited supply.
- `tests/fixtures/m10/dqa10-current-probe-program.json` — the required probes
  and conditions.
- `scripts/qualification/audit_probe_data.py` — the audit script.
- `tests/general/evaluation/test_probe_data_adequacy.py` — the contract tests.

## What this changes

The four probe contracts can be specified now, but no probe may be reported as a
capability result until its source findings and its condition findings both
clear. The repair belongs to the scene and policy-observation sources, not to a
probe-specific loader.
