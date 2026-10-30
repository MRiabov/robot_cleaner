# Agent Task: M9 LOAD-1 Fixture Runtime Mapping

Status: `[-]` Fixture implementation complete; not accepted
Owner: Maksym Riabov
Branch: `feature/m9-load1-runtime-mapping`
Base: `origin/feature/m9-envf1-complete-admission`

## Outcome

The accepted P2 fixture loader returns a complete, inspected mapping from every
sidecar semantic root to its Genesis runtime entity and locator. It rejects
missing, extra, divergent, duplicated, or wrong-kind runtime materialization
after destroying the partially built scene. In particular, every
`KINEMATIC_VISUAL` member must be an actual Genesis `KinematicEntity`, not a
fixed or collision-disabled `RigidEntity`.

This is a stacked fixture-hardening follow-up to ENVF-1 PR #135 and LOAD-1
foundation PR #94. It does not accept LOAD-1.

## Source Requirements

- Product requirement: [P0 software-only autonomy](../../product/prd.md)
- Implementation milestone:
  [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff)
- Owning architecture:
  [Simulation architecture](../../software/simulation/architecture.md)
- Execution boundary:
  [M9 authorized fixture work](./m9-execution-boundary-2026-07-14.md)
- Delivery tracker: [`LOAD-1`](./m9-implementation-tracker.md#delivery-map)

## Dependencies

- PR #135 must merge first because it supplies structural P2 sidecar and asset
  closure admission.
- PR #94 supplies the existing P2 fixture loader foundation.
- Final LOAD-1 remains blocked on accepted M8 qualified spawns and M3-R1 motion.

## In Scope

- Complete sidecar-to-runtime mapping validation after Genesis scene assembly.
- Explicit runtime entity kind and name in the fixture load result.
- Fail-closed mismatch reasons and scene destruction on every post-build
  failure.
- Fake deterministic mutation tests and one explicit Genesis qualification
  test for the independently constructed role-aware scene.

## Out Of Scope

- Full M8 site loading, native site terrain identity, or imported-asset closure.
- Robot assembly, initial-state application, spawn qualification, or relocation.
- Drive/mast commands, observations, traces, policy input, or acceptance claims.

## Contracts And Invariants

- The expected runtime semantic set is exactly the admitted sidecar entry set.
- Every mapping value equals the sidecar geometry prim path for that semantic
  ID.
- Every runtime entity name equals its stable semantic ID.
- `KINEMATIC_VISUAL` maps only to `KinematicEntity`; static and dynamic rigid
  fixture members map only to `RigidEntity`.
- A failure after scene construction destroys that scene before propagating a
  stable `LOAD_RUNTIME_*` reason.
- LOAD does not export, rewrite, repair, or choose alternate geometry.

## Acceptance Scenarios

### Scenario: Complete fixture mapping

- Given an ENVF-admitted P2 stage and sidecar fixture,
- When Genesis materializes it through the role-aware loader,
- Then every sidecar entry has one matching binding, runtime name, locator, prim
  path, and expected entity kind.

### Scenario: Divergent runtime mapping

- Given a loader result with a missing, extra, wrong-path, wrong-name, or
  wrong-kind member,
- When LOAD validates the result,
- Then it raises a stable mismatch reason and destroys the scene.

## Model And Data Work

Not applicable. This batch validates deterministic simulator materialization
and owns no model responsibility or policy-quality evidence.

## Required Verification

```bash
just check
just file-size
uv run --locked pytest tests/genesis/environment/test_residential_load_fixture.py -q
uv run --locked pytest -n 0 tests/genesis/environment/test_residential_load_fixture.py \
  -m genesis_qualification -q
just test-general
just ci
```

## Demonstration Or Evaluation Artifacts

The explicit Genesis qualification test independently creates the accepted P2
fixture, materializes all roles, and inspects the returned runtime entity
kinds. Independent scene construction belongs outside the one-build ordinary
CI atlas. This is fixture evidence only and does not demonstrate a complete M8
reset or motion-backed job.

## Documentation Impact

Record the added fixture boundary and mandatory complete-source rerun in the M9
execution tracker. Do not check the LOAD-1 acceptance row.

## Open Decisions And Escalation Points

- Exact qualified-spawn and robot initial-state consumption remains deferred to
  accepted M8 and M3-R1 sources; this batch must not invent either contract.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration evidence is reproducible.
- [x] Structured rejection reasons are used.
- [x] Canonical documentation remains accurate.
- [x] No motion, spawn, or full-M8 acceptance claim is included.
