# M8 O8 Vehicles And Ordinary Assets Completion

Status: In progress — acceptance review and dynamics evidence pending
Owner: Maksym Riabov
Branch: `feature/m8-o8-ordinary-assets-completion`
Base: `feature/m8-o7-vegetation-completion`
Pull request: [#153](https://github.com/MRiabov/robot_cleaner/pull/153)

## Outcome

Generated residential scenes will contain realistically proportioned,
recognisable imported CC0 vehicles, bicycles, tools, tyres, furniture,
toys, hose equipment and storage clutter. Every selected object resolves
through one hash-bound catalog path to the exact prepared runtime GLB loaded by
Genesis. Lightweight project-authored equivalents remain available only to
explicit non-acceptance CI, quick-pipeline and synthetic-training profiles.

## Source Requirements

- Product requirements `ENV-001` through `ENV-010`.
- M8 O8 in the software implementation plan and M8 delivery tracker.
- Simulation architecture sections 5.1.1 through 5.1.7.
- [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets)
  aggregate composition,
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
  CC0/project-owned asset sourcing, and
  [imported-assets ADR 02](../../simulation/scene/features/imported-assets/ADR.md#02-the-runtime-glb-keeps-its-source-up-axis-the-usd-layer-is-z-up)
  runtime GLB axis boundary.

## Dependencies

- O5/O6 implementation and O7 review candidate, stacked in merge order.
- Accepted P4 preparation, provenance, derived-USD and exact-runtime-GLB
  contracts.

## In Scope

- A curated Poly Haven-first imported CC0 catalog covering sedan, bicycle,
  shovel, tyre, bench, patio furniture, toy, hose reel and
  storage/debris, with individually verified CC0 gap sources where Poly Haven
  has no suitable family.
- Van and wheelie-bin remain optional development fixture families. Accepted
  profiles do not generate or select them, and they cannot count as M8
  acceptance evidence.
- An explicit catalog-origin/profile split that preserves compact
  project-authored assets for CI/debug and labelled synthetic use while making
  them mechanically unselectable by accepted M8 consumers.
- Shared deterministic source generation, preparation, catalog lookup,
  transforms, bounds, roles and exact Genesis runtime loading.
- Integrated seeded placement and task-clearance effects.
- Isolated and integrated actual-Genesis visual evidence.

## Out Of Scope

- Branded vehicles or consumer products, high-detail interiors, deformable
  hoses, articulated bicycle physics, production perception transfer and O9
  external context.
- Any new imported source for the optional van or wheelie-bin families.

## Contracts And Invariants

- Kenney, Quaternius and comparable stylized packs are absent from every
  selectable catalog path.
- Family-specific geometry creation is offline-only. Runtime composition is a
  generic catalog loop and never branches on Genesis behavior per asset family.
- Accepted catalog sources are imported, pinned `CC0-1.0`, metre-normalized,
  unbranded and below their
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
  triangle/texture ceilings.
- `CI_FIXTURE`, `QUICK_PIPELINE_REVIEW`, and `SYNTHETIC_TRAINING` may select the
  project-authored fixtures. `M8_RUNTIME`, `M8_REVIEW`, `PERCEPTION_EVAL`, and
  `ENV_012` reject a local fixture for any acceptance-selected family with
  `O8_IMPORTED_CATALOG_REQUIRED`.
- Accepted profiles select 13 required imported families. Van and wheelie-bin
  are ignored even when their local fixture manifests are present in a
  development lock.
- Reachable or protected objects retain static/dynamic collision truth; an
  object proven outside the task region may be collision-free visual context.
- Genesis composition raises each `DYNAMIC_RIGID` asset by the greater of
  `0.005 m` or one percent of its prepared height. This bounded initial
  clearance prevents a runtime collision mesh from starting interpenetrated
  because of SDF discretization while leaving neutral placement, task-clearance
  truth, and every static collider exactly grounded.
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
- When the vehicle, bicycle, patio-chair and hose-reel bounds are compiled.
- Then at least one route or base-clearance outcome changes while nominal access
  remains available.

### Scenario: movable asset starts clear of support

- Given a loose O8 asset classified as `DYNAMIC_RIGID`.
- When its referenced stage instance is composed for Genesis.
- Then its prepared lower bound starts at the declared bounded clearance above
  neutral support, while equivalent static colliders retain zero clearance.

### Scenario: inadmissible asset fails closed

- Given a missing, altered, unlicensed or stylized selectable asset record.
- When the catalog is prepared or resolved.
- Then O8 rejects it before runtime materialization.

## Model And Data Work

No learned model is changed. Project-authored fixtures may later contribute to
an explicitly labelled synthetic-training ablation, but their samples retain a
distinct origin/domain label and cannot count as realistic-scene coverage or
sealed evaluation data.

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

`just render-m8-o8-local-fixtures` writes explicit non-acceptance pipeline
diagnostics to `artifacts/milestone-8/o8-local-fixtures/`. Its manifest claim
boundary states that the project-authored assets prove only preparation, hash,
OpenUSD, material and Genesis-render plumbing. The earlier 79 isolated and 25
integrated images are reclassified under this boundary and cannot accept O8.
The imported-CC0 review portfolio is generated from the 13-family accepted
selection; optional fixture families are absent from its stage and evidence.

## Validation Record

- `just check`: passed.
- `just file-size`: passed; the shared residential generator remains below the
  repository hard limit after ordinary-object assembly was extracted into its
  narrow owning module.
- Catalog-split focused tests: 9 passed, with the raw referenced-USD
  qualification test deselected.
- Full general and Genesis validation is delegated to the GitHub CI worker for
  this iteration; it is not duplicated locally.

## Documentation Impact

The tracker remains **Not accepted** pending exact-runtime visual review and
movable-object dynamics evidence. Missing imported van or wheelie-bin assets
are not blockers because accepted selectors do not select those families.

## Open Decisions And Escalation Points

- Any request for a non-project-owned or non-CC0 asset requires a license and
  architecture decision rather than a silent catalog addition.

## Completion Checklist

- [x] Observable outcome is implemented with the 13 selected imported CC0
      assets.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [ ] Required imported-asset demonstration or evaluation evidence is
      reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
