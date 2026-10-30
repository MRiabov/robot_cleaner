# Agent Task: Audit The Exact Data Used By M10 Model Probes

Status: In progress
Owner: Maksym Riabov
Branch: `feature/m10-dqa10-input-audit`
Base: `feature/m10-evid1-experiment-records` / PR #173, after PR #165

## Outcome

DQA-10 can audit a versioned manifest for each of the four M10 real-model
probes and answer, with structured failures:

1. Are all required input and label roles present and available?
2. Do they come from accepted, digest-matched M9 sources?
3. Are policy, training, and evaluator views kept separate?
4. Are scene, sensor, frame, job, window, pane, sequence, and population
   identities sufficient to join the records safely?
5. Are frames, units, calibration, timestamps, actions, and outcomes aligned?
6. Does every preregistered probe condition have at least one complete sample?

Every failure names the earliest source owner and the M10 results or contracts
that must be regenerated. The current M9 audit is expected to fail honestly;
that failure is the verified result, not a reason to invent model-ready data.

## Source Requirements

- Product requirements: `AUT-006`, `AUT-009`, and `AUT-010`.
- Implementation milestone:
  [M10 DQA-10](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation).
- Owning architecture:
  [AI/ML data boundary](../../software/ai-ml/architecture.md#14-real-model-probes-start-with-contract-work).
- Delivery batch:
  [`DQA-10`](./robotic-policy-execution-tracker.md#m10-batches-policy-contracts-and-evidence-foundation).
- Common-source dependency: [M9 DQA-9](./m9-dqa9-consumer-source-coverage.md).

## Dependencies

- PR #165 supplies the readable M10 probe and request requirements.
- PR #173 supplies EVID-1 and must merge before this dependent PR.
- DQA-9 remains `[-]`: current source manifests are implemented but not
  accepted and the required M9 observation, truth, trace, and population
  portfolio is incomplete.

## In Scope

- A strict, immutable, simulator-neutral manifest for exact probe artifacts.
- Four versioned requirements: image-space perception, learned 3D/spatial
  reconstruction, slow reasoning, and fast embodied action.
- Per-artifact source revision/digest, view, split, stable identities, channel
  state, frame, unit, calibration, sequence, and simulation-time metadata.
- Cross-artifact synchronization, action/result ordering, view isolation,
  source maturity, and condition coverage checks.
- An explicit assessment of reusable `feature/p0-model-integration` examples at
  revision `963f619`.
- A deterministic report, command-line audit, current-source fixture, accepted
  positive fixture, mutation tests, and earliest-owner routing.

## Out Of Scope

- Repairing M8/M9 data sources or changing their acceptance state.
- Generating missing pixels, depth, truth, traces, labels, or population units.
- Selecting a real model, prompt, checkpoint, metric threshold, or model
  provider.
- Running MLP-10 probes or freezing KRN-1/PROP-1.
- Treating a fixture manifest as accepted data or model capability evidence.

## Probe Requirements

### Image-space perception

Requires policy-visible RGB plus separately stored training semantic labels and
visibility/missingness truth, joined by stable scene, sensor, frame, sequence,
window, pane, and population identity. At least visible and occluded conditions
must be represented.

### Learned 3D or reconstruction

Requires synchronized policy-visible RGB, depth, camera calibration, and
policy-safe localization plus separately stored spatial training truth. Frames,
metres/pixels, calibration revision, and scene/sensor/sequence identity must
agree. Exact evaluator pose cannot substitute for policy localization.

### Slow reasoning

Requires policy-visible observation, job state, mission context, policy
history, and runtime state plus separately held evaluator outcome truth. Normal,
ambiguous, and recovery conditions must be represented without embedding the
outcome in model input.

### Fast embodied action

Requires an ordered policy-visible observation history, policy localization,
runtime state, action command and command result plus separately held evaluator
safety/job outcomes. Navigation, alignment/cleaning, and safe-rejection
conditions must be represented. Command time must not follow its result or
terminal outcome.

## Contracts And Invariants

- All persisted contracts use `extra="forbid"`, strict values, immutable
  Pydantic models, canonical ordering, finite numeric values, and stable codes.
- `AVAILABLE` artifacts require a digest and safe reference. Missing, occluded,
  unsupported, and stale artifacts require a structured reason and carry no
  fabricated payload.
- Exact source revision and evidence digest must match the DQA-9 source catalog.
- Every required source must be `ACCEPTED`; implemented-unaccepted or fixture
  sources remain blockers.
- Policy inputs cannot carry training labels, spatial truth, expected outcomes,
  exact simulator pose, or other evaluator-only answers.
- Required roles are checked per sample. A role supplied by another sample or
  view cannot fill the gap.
- Shared join identities and population units must agree inside a sample.
- Synchronized observation roles have identical simulation timestamps and
  sequence IDs. Action, result, and outcome records are monotonic.
- Every failure includes its earliest owner and non-empty invalidation targets.
- A report passes only in acceptance mode with every probe complete and the
  legacy-contract assessment resolved.

## Acceptance Scenarios

### Complete accepted probe portfolio

- Given accepted digest-matched M9 sources and complete samples for every
  required condition,
- when DQA-10 runs in acceptance mode,
- then every probe is covered and the report passes deterministically.

### Current M9 portfolio

- Given the source state documented by the M9 tracker,
- when DQA-10 runs,
- then it fails with explicit missing/unaccepted observation, truth, trace, and
  population evidence routed to their M9 owners; no model probe is marked ready.

### Privileged truth leaks into a model input

- Given evaluator spatial truth or expected outcome marked as policy-visible,
- when the manifest is audited,
- then DQA-10 reports a view-boundary failure and invalidates the affected probe
  and downstream contract findings.

### RGB and depth are not synchronized

- Given otherwise complete 3D input whose RGB and depth timestamps differ,
- when the manifest is audited,
- then DQA-10 reports temporal misalignment rather than silently pairing them.

## Required Verification

```bash
just development-dispatch 'uv run --locked pytest -q tests/general/evaluation/test_probe_data_adequacy.py'
just development-dispatch 'just check'
```

The executable current-source audit must exit nonzero and reproduce its checked
in report byte-for-byte. A complete accepted test portfolio must pass, and
mutations must exercise each failure family.

## Demonstration Or Evaluation Artifacts

```bash
uv run --locked python scripts/qualification/audit_probe_data.py \
  --sources tests/fixtures/m10/dqa10-current-source-catalog.json \
  --program tests/fixtures/m10/dqa10-current-probe-program.json \
  --output <path> --acceptance
```

The checked-in report is
`tests/fixtures/m10/dqa10-current-audit-report.json`. It is expected to fail and
is evidence of known upstream gaps, not an accepted dataset.

## Documentation Impact

- Record the executable contract and current verified result in the M10 guide.
- Mark DQA-10 `[-]` after the implementation evidence exists; retain the
  explicit DQA-9 and source-remediation blockers.
- Record why the older pane proposal fixtures are not model-ready evidence.

## Completion Checklist

- [x] Exact probe-data contracts and requirements are implemented.
- [x] Complete, current-failure, view-leakage, timing, source, and mutation
      paths are tested.
- [x] Current-source report regenerates byte-for-byte and fails honestly.
- [x] Every failure routes to an earliest owner and invalidation target.
- [x] Required focused tests pass through the development dispatcher.
- [x] `just development-dispatch 'just check'` passes.
- [x] Documentation and authoritative tracker match the verified result.
- [x] Dependent PR identifies merge order, artifacts, blockers, and reviewer
  focus.
