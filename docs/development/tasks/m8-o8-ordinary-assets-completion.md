# M8 O8 Vehicles And Ordinary Assets Completion

Status: Ready for independent review
Owner: Maksym Riabov
Branch: `feature/m8-o8-ordinary-assets-completion`
Base: `feature/m8-o7-vegetation-completion`
Pull request: [#153](https://github.com/MRiabov/robot_cleaner/pull/153)

## Outcome

Generated residential scenes contain realistically proportioned, recognisable
vehicles, bicycles, bins, tools, tyres, furniture, toys, hose equipment and
storage clutter. Every selected object resolves through one hash-bound catalog
path to the exact prepared runtime GLB loaded by Genesis, with explicit
project-owned provenance, metre normalization, bounds and collision policy.

## Source Requirements

- Product requirements `ENV-001` through `ENV-010`.
- M8 O8 in the software implementation plan and M8 delivery tracker.
- Simulation architecture sections 5.1.1 through 5.1.7.
- Decision 0004 aggregate composition, Decision 0005 CC0/project-owned asset
  sourcing, and Decision 0007 runtime GLB axis boundary.

## Dependencies

- O5/O6 implementation and O7 review candidate, stacked in merge order.
- Accepted P4 preparation, provenance, derived-USD and exact-runtime-GLB
  contracts.

## In Scope

- A compact project-owned catalog covering sedan, van, bicycle, wheelie bin,
  shovel, tyre, bench, patio furniture, toy, hose reel and storage/debris.
- Shared deterministic source generation, preparation, catalog lookup,
  transforms, bounds, roles and exact Genesis runtime loading.
- Integrated seeded placement and task-clearance effects.
- Isolated and integrated actual-Genesis visual evidence.

## Out Of Scope

- Branded vehicles or consumer products, high-detail interiors, deformable
  hoses, articulated bicycle physics, production perception transfer and O9
  external context.
- Publication to the owner-selected Hugging Face namespace. Local immutable
  manifests and hashes remain reviewable while that external authority is
  unavailable.

## Contracts And Invariants

- Kenney, Quaternius and comparable stylized packs are absent from every
  selectable catalog path.
- Family-specific geometry creation is offline-only. Runtime composition is a
  generic catalog loop and never branches on Genesis behavior per asset family.
- Every source is `PROJECT-OWNED`, Z-up, metre-normalized, unbranded and below
  its Decision 0005 triangle/texture ceiling.
- Reachable or protected objects retain static/dynamic collision truth; an
  object proven outside the task region may be collision-free visual context.
- Missing files, hashes, family IDs, geometry, support or role decisions fail
  closed with stable O8 reasons before Genesis build.

## Acceptance Scenarios

### Scenario: exact prepared runtime asset

- Given any selectable O8 catalog family.
- When its integrated stage and Genesis review are materialized.
- Then its referenced USD facts, source/runtime provenance and runtime GLB hash
  agree, and Genesis loads that exact GLB rather than a placeholder box.

### Scenario: occupied-site clutter changes clearance

- Given the fixed dense-clutter site.
- When the vehicle, bicycle, bin and hose-reel bounds are compiled.
- Then at least one route or base-clearance outcome changes while nominal access
  remains available.

### Scenario: inadmissible asset fails closed

- Given a missing, altered, unlicensed or stylized selectable asset record.
- When the catalog is prepared or resolved.
- Then O8 rejects it before runtime materialization.

## Model And Data Work

No learned model is changed. The project-owned source models are deterministic
code-derived artifacts with explicit revision, license and SHA-256 closure.

## Required Verification

```bash
just check
just file-size
uv run pytest -q <focused O8 and affected general tests>
just check-genesis-lifecycle
just ci-genesis
```

## Demonstration Or Evaluation Artifacts

- Hash-bound isolated catalog views for every family.
- Integrated front/rear dense-clutter views from the exact selected GLBs.
- Shaded, semantic-ID, collision-role, normal, edge and world-bounds passes.

The exact Genesis review output is reproducible with
`just render-m8-o8-ordinary-assets` at
`artifacts/milestone-8/o8-ordinary-assets/`. The isolated catalog manifest
binds 79 artifacts for 12 runtime assets across 13 views and six passes. The
integrated manifest binds 25 artifacts across four views and six passes, with
421 scene mappings. Both manifests retain `PENDING_VISUAL_INSPECTION` so that
this implementation handoff cannot self-accept the batch.

Internal visual QA inspected every shaded catalog and integrated view plus the
representative semantic-ID, collision-role, normal, edge and world-bounds
diagnostics. The 12 objects are upright, grounded, recognisable and materially
distinct; the integrated front-drive and rear-clutter views preserve the
nominal site routes while exposing the sedan, bicycle, movable bin, bench and
hose reel in their task context.

## Validation Record

- `just check`: passed.
- `just file-size`: passed; the shared residential generator remains below the
  repository hard limit after ordinary-object assembly was extracted into its
  narrow owning module.
- Focused O8/access tests: 39 passed, one qualification test deselected.
- `just ci-general-full`: 643 passed in 295.65 seconds.
- `just ci-genesis`: 57 passed, 178 deselected in 102.90 seconds, with exactly
  one Genesis initialization, scene, build and teardown.

## Documentation Impact

The tracker remains **Not accepted**. This task and its PR hand off evidence for
independent review; implementation does not self-accept O8.

## Open Decisions And Escalation Points

- Owner namespace/publication authority is still required before the derived
  catalog can satisfy the Decision 0005 Hugging Face distribution requirement.
- Any request for a non-project-owned or non-CC0 asset requires a license and
  architecture decision rather than a silent catalog addition.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and reviewer focus.
