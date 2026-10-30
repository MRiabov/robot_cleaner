# Agent Task: Admit A Real Residential Source Into M9

Status: `[-]` In progress
Owner: Maksym Riabov
Branch: `feature/m9-envf1-residential-source`
Base: `feature/m8-o5-o6-completion`

## Outcome

An O1--O6 residential scene can be published as an immutable neutral-manifest,
OpenUSD-stage, sidecar, asset-closure, revision, and qualified-spawn bundle and
admitted through the final `ENVF-1` contract without initializing Genesis.
Qualified and default spawn identifiers are derived from the exact neutral
manifest rather than trusted from caller-supplied registration metadata.

This is development integration against the O5/O6 stack. It does not accept
O5/O6, `ENVF-1`, `LOAD-1`, M8, or M9.

## Source Requirements

- Product requirement: [P0 product requirements](../../product/prd.md).
- Implementation milestone:
  [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff).
- Owning architecture:
  [procedural environment generation](../../software/simulation/architecture.md#51-p0-procedural-residential-environment-generation).
- Execution batch: [`ENVF-1`](./m9-implementation-tracker.md#delivery-map).
- Related decisions:
  [OpenUSD aggregate composition](../../simulation/scene/ADR.md#0004-scenes-compose-from-aggregates-region-trees-and-asset-leaves).

## Dependencies

- Merged M9 fixture foundations through PRs #63, #68, and #135.
- O5/O6 development source at `feature/m8-o5-o6-completion`; merge or accept
  that source before retargeting this branch to `main`.
- Accepted M3-R1/R6 robot revision for the spawn revision binding. This task
  records the binding but does not materialize the robot.

## In Scope

- Serialize one exact O1--O6 neutral residential manifest.
- Publish its O6 compiled stage, sidecar, reachable asset closure, revision
  bundle, and development registration manifest.
- Re-derive qualified/default spawn identifiers from the neutral manifest on
  every registration load.
- Verify artifact bytes, sidecar inventory, closure membership, and the scene's
  generator, asset, robot, and task revisions before `LOAD-1` can run.
- Provide a deterministic preparation recipe plus success and mutation tests.

## Out Of Scope

- Genesis initialization, robot reset-state application, support/contact
  requalification, chassis/mast motion, sensor observations, traces, and task
  outcomes.
- O7--O9 sources, imported runtime assets, the final 1,000-scene corpus, or
  `M8-FINAL`/M9 acceptance.
- Making neutral task truth or exact spawn transforms policy-visible.

## Contracts And Invariants

- Artifact and revision admission completes before backend initialization.
- The neutral manifest owns spawn qualification and default selection.
- Serialized registration data cannot add, remove, or replace qualified spawn
  identifiers without rejection.
- Generator, asset-catalog, robot, and task revisions match the neutral
  manifest exactly.
- The session-facing factory continues to expose only request and environment
  configuration digests.
- The registration loader imports neither Genesis nor `pxr`.
- The development producer has the permanent claim boundary
  `ARTIFACT_AND_SPAWN_ADMISSION_ONLY`; source acceptance remains external.

## Acceptance Scenarios

### Scenario: exact O5/O6 development source is admitted

- Given an O5/O6-generated residential manifest and its compiled O6 bundle.
- When the M9 registration is written, reloaded, and passed to the factory.
- Then exact artifact/revision validation passes and the manifest-owned default
  qualified spawn is resolved without starting `LOAD-1`.

### Scenario: serialized registration invents a spawn

- Given a valid registration whose serialized qualified-spawn list is changed.
- When the registration is reloaded.
- Then admission fails with `SPAWN_SOURCE_MISMATCH` before backend startup.

### Scenario: source revision or bytes change

- Given a published registration.
- When its neutral bytes or robot revision disagree with the registered source.
- Then admission fails structurally and the loader is never invoked.

## Model And Data Work

Not applicable. This task publishes simulator source data but introduces no
model, training dataset, learned output, or policy responsibility. `DQA-9`
remains open and this development bundle is not accepted source evidence.

## Required Verification

```bash
just check
uv run --locked pytest -q tests/environment_generation/test_residential_environment_source.py
just prepare-m9-residential-source
```

## Demonstration Or Evaluation Artifacts

`just prepare-m9-residential-source` writes a reproducible development bundle
beneath `artifacts/milestone-9/environment-source/`. The output is ignored
runtime evidence and must retain the admission-only claim boundary. Preparation
uses the exact O1 runtime specification rather than the planning-relief scene,
so the serialized terrain, mounted objects, access plan, and terrain-aligned
spawn are the same source family used by rigid spawn qualification.

## Documentation Impact

The M9 tracker records this as an active `ENVF-1` real-source integration batch.
No architecture or acceptance criterion changes.

## Open Decisions And Escalation Points

- O7--O9 may introduce referenced runtime assets. Their accepted bundle must
  populate the same closure contract rather than adding an implicit resolver.
- Acceptance maturity remains external to the producer; do not add a caller-
  controlled flag that can self-promote development evidence.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration artifact is reproducible.
- [x] Structured rejection reasons are used.
- [x] Canonical documentation remains accurate.
- [x] No unrelated M8 or `LOAD-1` behavior is included.
- [ ] PR description identifies the dependent merge order and claim boundary.
