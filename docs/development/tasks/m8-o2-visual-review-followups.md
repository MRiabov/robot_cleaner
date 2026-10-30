# Agent Task: Repair M8 O2 Visual Review Defects

Status: In progress
Owner: Maksym Riabov
Branch: `fix/m8-o2-visual-review-followups`
Base: `origin/main` at `a4a033d4afe35dc5e779c08e63ee67bf2a9b90ac`

## Outcome

Every concrete defect identified while reviewing the current
`m8-o2-runtime-review-v8` structural-house portfolio is reproducible from its
fixed seed, repaired in the owning neutral geometry or material path, protected
by a focused regression test, and visible as corrected actual-Genesis evidence.
The resulting implementation remains pending independent O1/O2 acceptance.

## Source Requirements

- Product requirements: `ENV-001` through `ENV-013` in
  [the PRD](../../product/prd.md).
- Implementation milestone: M8 in the
  [software implementation plan](../../software/implementation-plan.md).
- Owning delivery contract: O1 and O2 in the
  [M8 implementation tracker](m8-implementation-tracker.md).
- Current evidence boundary:
  [M8 O2 structural-house review](../m8-o2-visual-review.md).
- Related decisions:
  [aggregate scene composition](../../simulation/scene/ADR.md#0004-scenes-compose-from-aggregates-region-trees-and-asset-leaves)
  and
  [M8 asset sourcing and distribution](../../simulation/scene/features/imported-assets/ADR.md#0005-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).

## Dependencies

- The merged O1 terrain-bound road/drive corrections and O2 v8 extension,
  glazing, roof-closure, drainage, and foundation corrections on `origin/main`.
- The retained v8 portfolio at
  `/tmp/m8-o2-v8-extension-clearance-20260717-1231` is diagnostic input only;
  changed geometry or renderer digests require fresh evidence.

## In Scope

- Reproduce each reviewer-reported O1/O2 visual or structural defect against a
  named fixed profile, seed, camera, and pass.
- Repair the earliest owning generator, geometry, relationship, material,
  validation, or Genesis-review path.
- Add focused success and mutation coverage with stable rejection reasons where
  invalid geometry is involved.
- Regenerate the affected shaded, edge, normal, semantic-ID, world-bounds, and
  collision views through the actual Genesis runtime path.
- Update the O1/O2 review record with the new revision, commands, artifact
  location, and implementer observations without claiming independent
  acceptance.

## Out Of Scope

- Self-accepting O1, O2, or `M8-FINAL`.
- Reusing pre-remediation images as current evidence.
- Expanding into O3-O9 feature delivery unless a reported defect proves that an
  already materialized object violates an O1/O2 structural contract.
- Replacing actual Genesis renders with diagrams, projected bounds, or
  separately authored illustration geometry.
- Robot-motion, policy, model-training, or physical-readiness claims.

## Contracts And Invariants

- Exactly one canonical scene-wide height map and one native Genesis `Terrain`
  remain the ground authority.
- Roads, drives, lawns, gravel, and other ordinary ground finishes remain
  terrain material regions rather than raised support boxes.
- House walls, apertures, roofs, gables, extensions, drainage, and foundations
  preserve stable semantic ownership and compile through the shared geometry
  path.
- Windows remain wall-local aperture assemblies projected once into world
  coordinates, with recessed frames/panes and physical exterior sills.
- Every changed runtime or renderer digest invalidates the affected prior
  visual evidence.
- Invalid placement or attachment fails before Genesis materialization with a
  stable reason; the generator does not silently move or simplify the object.

## Acceptance Scenarios

### Scenario: reviewer-reported defect is repaired

- Given a named v8 profile, seed, camera, and pass that exposes a concrete
  defect,
- When the corrected scene is compiled, exported, materialized, and rendered,
- Then numeric geometry evidence and the actual Genesis view both show the
  corrected relationship without changing unrelated task truth.

### Scenario: invalid geometry cannot regress silently

- Given a mutation that recreates the displaced, floating, intersecting,
  uncovered, or unsupported relationship,
- When neutral validation or export runs,
- Then it fails before Genesis with the owning stable rejection reason.

### Scenario: review evidence remains honest

- Given a geometry, material, or renderer digest change,
- When the review portfolio is prepared,
- Then superseded images cannot satisfy the current revision and all affected
  prescribed passes are regenerated from runtime geometry.

## Model And Data Work

Not applicable. This task repairs deterministic procedural geometry and its
Genesis review evidence; no model owns an observation, decision, or action.

## Required Verification

```bash
just check
just file-size
just test-general
```

Additional verification:

- Focused tests for every changed O1/O2 owner and failure mutation.
- Focused Genesis review tests for every affected camera/pass.
- `just render-m8-o2-structural-forms <ignored-artifact-path>` after the final
  geometry revision.
- Full `just ci` before the PR is marked ready.

## Demonstration Or Evaluation Artifacts

- A fresh ignored O2 structural-form portfolio for all affected fixed forms.
- Per-scene manifests binding seed, scene digest, stage/sidecar inventory,
  runtime mapping, camera calibration, and image digests.
- Concrete implementer observations for each changed shaded and diagnostic
  view; independent acceptance remains a separate review.

## Documentation Impact

- Update `docs/development/m8-o2-visual-review.md` whenever the implementation
  or review revision changes.
- Update the M8 tracker only to describe implementation state or a new blocker;
  do not mark an acceptance checkbox from this implementing context.

## Open Decisions And Escalation Points

- A reviewer request that changes an M8 product requirement, weakens a
  structural/safety invariant, or expands the supported object-family scope
  must be escalated before implementation.
- A purely aesthetic preference is fixed only when it affects recognisability,
  geometry coherence, material plausibility, perception usefulness, or an
  explicit M8 review criterion.

## Completion Checklist

- [ ] Every reported defect is reproduced and repaired.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Fresh Genesis evidence is reproducible and inspected.
- [ ] Stable rejection reasons cover invalid structural relationships.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated O3-O9 or P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and
  reviewer focus.
