# Agent Task: M9 DQA-9 Downstream Data-Supply Coverage

Status: `[-]` Implemented; acceptance remains blocked on accepted source
evidence Owner: Maksym Riabov Branch: `feature/m9-dqa9-consumer-source-coverage`
Base: `origin/feature/m9-load1-runtime-mapping`

## Outcome

DQA-9 can answer whether every downstream data gate from DQA-10 through DQA-22
maps to available, accepted artifacts or repeatable generators with the required
capabilities, population splits, truth views, temporal support, diversity
strata, sample units, and outcome sealing.

The report fails closed for missing or immature sources and routes each gap to
the earliest owner. This batch does not declare current M8/M9 data adequate.

## Source Requirements

- Product requirements: `ENV-008`, `ENV-011`, `ENV-012`, `AUT-009`, `AUT-010`.
- Implementation milestones: M9 DQA-9 and the DQA-10 through DQA-22 consumers.
- Architecture: robot-policy data-adequacy and back-routing boundary.
- Delivery tracker: M9 `DQA-9` and later consumer-specific DQA gates.

## Dependencies

- PR #135 supplies complete ENVF fixture admission.
- PR #136 supplies stricter LOAD fixture runtime mapping.
- PR #99 supplies the existing fixture invariant audit and failure taxonomy.
- Final DQA-9 still requires accepted M8 sources, representative measured M9
  traces, real population reservations, and M3-R1 motion-backed evidence.

## In Scope

- Versioned downstream consumer/source capability contracts.
- Explicit source maturity, revision, evidence digest, splits, strata, views,
  repeatability, temporal support, unit counts, isolation, and sealing.
- One canonical common-source requirement for each DQA-10 through DQA-22 gate.
- Deterministic coverage and failure reports with earliest-owner routing.
- A command-line preflight that reads a versioned source catalog, writes the
  complete report, and exits nonzero when downstream supply is inadequate.
- Registration of the real M8 residential generator as measured,
  `IMPLEMENTED_UNACCEPTED` supply, with its revision, exact scene units,
  evidence digest, and coverage tags derived from generated scene specs.
- Mutation tests for every insufficiency class.

## Out Of Scope

- Creating synthetic placeholder pixels, trajectories, labels, or model data.
- Passing any DQA gate from fixture declarations.
- Selecting models, prompts, checkpoints, action representations, or operating
  slice ownership.
- Replacing each later gate's consumer-specific empirical audit.

## Acceptance Scenarios

### Complete accepted supply

- Given accepted source manifests satisfying one consumer requirement,
- when DQA-9 audits the mapping,
- then the coverage entry is complete and a non-fixture report can pass.

### Missing or inadequate generator

- Given a source mapping with missing capability, split, stratum, view,
  temporal support, repeatability, units, isolation, or sealing,
- when DQA-9 audits it,
- then the report fails with the matching structured failure and earliest owner.

### Fixture-only supply

- Given a structurally complete fixture mapping,
- when it is audited,
- then coverage is inspectable but the report cannot pass DQA-9 acceptance.

## Required Verification

```bash
just check
uv run --locked pytest tests/general/evaluation/test_data_adequacy.py -q
uv run --locked python scripts/qualification/audit_downstream_data_supply.py \
  --sources <catalog.json> --output <report.json> --acceptance
just test-general
just ci
```

Completed on 2026-07-17:

- `just check`
- `just file-size`
- `16 passed`:

  ```bash
  uv run --locked pytest tests/general/evaluation/test_data_adequacy.py \
    tests/environment_generation/test_environment_data_supply.py -q
  ```

- `just test-general` (`479 passed`)
- `just ci` (`479` general tests and `66` Genesis/rendering CI tests passed)

## Claim Boundary

This batch proves that insufficiency is machine-detectable before M10 or later
model work consumes data. It does not prove that currently accepted data exists.
Current missing sources remain named blockers and must be implemented by their
earliest M8-M21 owners before the corresponding gate can pass.
