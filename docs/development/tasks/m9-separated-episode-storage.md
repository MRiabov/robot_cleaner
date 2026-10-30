# Agent Task: Physically Separated M9 Episode Storage

Status: `[-]` Implemented against fixtures; representative measured episode open
Owner: Maksym Riabov
Branch: `feature/m9-separated-episode-storage`
Base: `origin/main`

## Outcome

M9 policy observations, training truth, evaluator truth, and raw traces are
written through four distinct filesystem capabilities. Immutable records are
content-addressed without exposing local paths. Raw trace records are appended
under an exclusive lock, hash-chained, and replayed only after complete
identity, sequence, time, schema, and chain validation.

The policy store can read and write only `PolicyObservationRecord`. Training
and evaluator joins require explicit privileged reader capabilities and an
identical complete `ObservationJoinKey` across the physically separate roots.

## Source Requirements

- Implementation milestone:
  [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff)
- Owning architecture:
  [AI/ML architecture](../../software/ai-ml/architecture.md)
- Detailed state: [M9 implementation tracker](./m9-implementation-tracker.md)

## Dependencies

- Merged `TRUTH-1` policy/training/evaluator schemas.
- Merged `TRACE-1` raw-record and deterministic replay schemas.
- Representative motion-backed population remains blocked by `LOAD-1B` and
  accepted M8 sources; this storage batch does not work around either blocker.

## In Scope

- Distinct policy, training, evaluator, and trace roots.
- Type-specific immutable writers/readers and opaque content references.
- Explicit authorized training and evaluator joins.
- Locked, hash-chained append-only raw traces with deterministic replay.
- Fail-closed namespace, digest, join, ordering, timing, and corruption checks.

## Out Of Scope

- Creating missing sensor labels, trajectories, outcomes, dynamic events, or
  accepted population supply.
- Model-ready dataset transformation or model training.
- Physical access-control deployment, remote object storage, encryption, or
  retention policy.
- M8, M9, model-backed policy, or autonomous qualification acceptance.

## Contracts And Invariants

- The four configured roots resolve to four distinct paths.
- A policy writer validates the runtime record type before any bytes are
  created; evaluator or training models cannot be written into that namespace.
- Immutable-record references contain namespace and SHA-256 identity only.
- Authorized readers require separate store capabilities and exact join-key
  equality; policy readers have no truth-store dependency or join method.
- A raw trace append validates the complete resulting `RawTrace` before one
  canonical JSONL envelope is written.
- Every trace envelope binds the canonical record digest and prior record
  digest. Partial, modified, reordered, identity-changing, or time-regressing
  streams reject; they are never repaired or filtered.

## Acceptance Scenarios

### Scenario: separately store and join one observation

- Given matching policy, training, and evaluator records,
- when each is appended through its own store and a privileged reader joins
  the required pair,
- then bytes exist only beneath the owning root and the complete join keys are
  identical.

### Scenario: reject cross-boundary or trace mutation

- Given a truth reference presented to the policy store, mismatched join keys,
  a duplicate sequence, time regression, partial line, or modified valid JSON,
- when read, join, append, or replay is attempted,
- then the operation fails and no rejected trace append changes the stream.

## Model And Data Work

- Business hypothesis and product-relevant outcome: later datasets and
  evaluators can consume the same raw episode identity without exposing oracle
  truth to policy inputs.
- Exact responsibility materially owned by the model: none; this is
  deterministic storage and authorization plumbing.
- Data responsibility: retain raw M9 views and alignment without generating,
  repairing, filtering, or relabelling data.
- Dataset, model, checkpoint, compute, metric, and qualification fields: not
  applicable until consumer-specific M10+ data work.
- Owning gate: `DQA-9`; representative accepted supply remains open.

## Required Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/general/simulation/test_separated_episode_storage.py tests/environment_generation/test_truth_separation.py tests/general/evaluation/test_raw_trace.py tests/environment_generation/test_residential_truth_binding.py tests/general/simulation/test_residential_trace_binding.py'
just development-dispatch 'just file-size'
```

## Demonstration Or Evaluation Artifacts

The focused tests create, close, reopen, and replay an isolated four-root
fixture store. A representative measured Genesis episode remains required
after the reset blocker is repaired.

## Documentation Impact

This task updates the M9 tracker and the owning `TRUTH-1` and `TRACE-1` task
records. It changes no policy observation, simulator, or evaluator schema.

## Open Decisions And Escalation Points

- Production filesystem principals, object-store namespaces, encryption,
  retention, and sealed-evaluator access belong to a later deployment decision.
- The current local filesystem implementation proves separation and failure
  semantics only; it is not a production security claim.

## Completion Checklist

- [x] Four-root observable storage outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Structured validation failures preserve append-only data.
- [x] Canonical M9 documentation is updated.
- [ ] A representative measured episode populates and replays all required
  available views.
- [ ] Every accepted compatible M8 source passes the storage contract.
