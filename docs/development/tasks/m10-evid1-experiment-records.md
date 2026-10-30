# Agent Task: Record Comparable Prediction And Policy Experiment Results

Status: In progress
Owner: Maksym Riabov
Branch: `feature/m10-evid1-experiment-records`
Base: `docs/m10-implementation-tracker` / PR #165, then `main`

## Outcome

The repository can create, validate, serialize, digest, and replay one
simulator-neutral M10 experiment record that answers five independent questions:

1. Did the prediction invocation complete?
2. Was the produced output correct for the declared model responsibility?
3. Did it change a policy decision?
4. Did deterministic authorization accept or reject the resulting proposal?
5. Did the evaluated job succeed, fail, remain incomplete, or go unevaluated?

The record preserves the true prediction origin and cannot use oracle evidence
to satisfy a model-backed claim. Missing, unsupported, timed-out, failed, and
unevaluated states remain explicit.

## Source Requirements

- Product requirements:
  [AUT-006, AUT-009, and AUT-010](../../product/prd.md#116-ai-perception-and-autonomy).
- Implementation milestone:
  [M10 policy contracts and evidence foundation](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation).
- Owning architecture:
  [learned responsibility](../../software/robot-policy/architecture.md#21-learned-responsibility-must-be-material),
  [oracle-to-model substitution](../../software/robot-policy/architecture.md#13-oracle-to-model-substitution),
  and
  [evaluation structure](../../software/robot-policy/architecture.md#15-evaluation-structure).
- Delivery batch:
  [`EVID-1`](./robotic-policy-execution-tracker.md#m10-batches-policy-contracts-and-evidence-foundation).
- Related decision:
  [policy ADR 01](../../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task)
  defines the later request/invocation boundary; this batch records its
  identities but does not implement it.

## Dependencies

- PR #165 supplies the readable M10 contract and schema decisions and must merge
  before this dependent PR.
- `DQA-9` remains unaccepted. This branch may deliver the tested EVID-1
  development foundation, but EVID-1 remains `[-]` until its accepted source
  dependency and independent acceptance evidence exist.

## In Scope

- Strict immutable Pydantic contracts for prediction-origin identity, artifact
  identity, evidence references, invocation result, capability assessment,
  policy-decision effect, deterministic authorization result, job result, and
  the combined experiment record.
- Origin-specific identity variants for model, oracle, deterministic, replay,
  stub, and hybrid paths.
- Validation proving a model-backed claim is supported only by a real model or
  by a hybrid that explicitly assigns that responsibility to a model.
- Explicit completed, failed, timed-out, unsupported, not-run, missing-result,
  and not-evaluated states.
- Canonical finite JSON serialization and stable SHA-256 digests.
- Deterministic example generation and a checked-in fixture.
- Success, failure, mutation, and round-trip tests.
- Documentation and tracker evidence updates that retain `[-]` status.

## Out Of Scope

- `DQA-10` source auditing or remediation.
- Implementing the
  [policy ADR 01](../../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task)
  model request/invocation transport.
- Selecting models, model providers, prompts, metrics, thresholds, or operating
  slices.
- Running a real model or claiming model capability.
- Defining final M21/M22 autonomous-attempt eligibility, denominator, or sealed
  qualification semantics.
- Changing runtime authorization or job-state behaviour.

## Contracts And Invariants

- All external/persisted contracts use strict, frozen Pydantic models and reject
  unknown fields.
- Prediction origin is a discriminated union. Origin-specific identity fields
  cannot be populated on another kind.
- Every capability assessment names the prediction-origin requirement it is
  intended to satisfy.
- `MODEL` evidence requires a model invocation. `HYBRID` evidence can satisfy a
  model requirement only for an explicitly model-owned responsibility.
- A completed invocation has an output artifact and no prediction failure. Every
  other invocation state has no output artifact and records a stable reason.
- Model-quality pass/fail requires a completed invocation. Prediction failures
  and unsupported paths remain unevaluated at the quality layer rather than
  being disguised as incorrect predictions.
- Policy effect, authorization, and job outcome are always present, using
  explicit `NOT_EVALUATED` values when a stage was not reached.
- Raw images, credentials, prompts, and hidden model reasoning are not fields in
  this schema. Only digests, revisions, safe references, metrics, and reason
  codes persist.
- Canonical serialization rejects NaN and infinity and is stable across repeated
  runs for the same record.
- The schema is simulator-neutral and contains no Genesis import or index.

## Acceptance Scenarios

### Scenario: Completed model output changes policy and is rejected safely

- Given: a completed model invocation with an output artifact, a failed
  target-selection quality assessment, and a changed policy target.
- When: the resulting proposal fails the deterministic site-boundary check.
- Then: the record independently reports completed invocation, failed model
  quality, changed decision, rejected authorization, and autonomous-incomplete
  job result; it serializes and digests deterministically.

### Scenario: Oracle evidence is presented for a model-backed requirement

- Given: a completed oracle invocation and a capability assessment declaring
  that model-backed evidence is required.
- When: the combined result is validated.
- Then: validation fails with a stable origin-mismatch reason rather than
  accepting oracle correctness as model performance.

### Scenario: Prediction timeout prevents later evaluation

- Given: a timed-out model invocation with a typed prediction failure.
- When: the combined record is created.
- Then: capability, policy effect, and authorization remain explicitly
  unevaluated, while the job may record autonomous incomplete; no empty output
  artifact is fabricated.

## Model And Data Work

Not applicable. This batch implements experiment-result plumbing and runs no
model. It cannot satisfy perception, reconstruction, reasoning, action, or
autonomy capability.

## Required Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/general/evaluation/test_policy_evidence.py'
```

Additional verification:

- Regenerate the checked-in example in a temporary directory and compare it
  byte-for-byte with the fixture.
- Run a secret/raw-image field-name scan over the serialized example.

## Demonstration Or Evaluation Artifacts

```bash
uv run --locked python scripts/qualification/generate_probe_fixture.py --output <path>
```

This command writes a deterministic example JSON record and prints its SHA-256
record digest. The checked-in expected output is
`tests/fixtures/m10/evid1-model-boundary-rejection.json`.

## Documentation Impact

- Add the task and executable-evidence links to the M10 implementation guide.
- Update the authoritative execution tracker with merged foundation evidence
  after the implementation PR merges; retain `[-]` until `DQA-9` and
  independent acceptance pass.

## Open Decisions And Escalation Points

- Final model-quality metrics and thresholds belong to later model work
  packages and are not selected here.
- Final autonomous-attempt outcome codes belong to M21 `EVAL-1`; this batch uses
  only broad success/failure/incomplete/not-evaluated states.
- Any need to persist raw sensor data in the result record would conflict with
  [policy ADR 01](../../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task)
  and requires an explicit decision revision.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just development-dispatch 'just check'` passes.
- [x] Required demonstration evidence regenerates byte-for-byte.
- [x] Structured faults and rejection reasons are used.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies dependency, validation, artifact, deferred work,
  and reviewer focus.
