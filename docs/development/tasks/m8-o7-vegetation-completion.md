# M8 O7 Vegetation Completion

Status: Ready for independent review
Owner: Maksym Riabov
Branch: `feature/m8-o7-vegetation-completion`
Base: `feature/m8-o5-o6-completion`
Pull request: [#152](https://github.com/MRiabov/robot_cleaner/pull/152)

## Outcome

The integrated residential generator produces grounded, recognisable front and
rear vegetation with distinct trunk, branch/canopy, root, hedge, shrub,
topiary, plant, and planter semantics. Reachable vegetation remains protected
and collidable; vegetation proven outside the conservative task-interaction
region is visual-only. Fixed cases visibly and geometrically demonstrate a
root- or branch-driven route, support, base-pose, or mast-clearance effect.

## Source Requirements

- Product requirement: `ENV-001` through `ENV-010` in
  [the PRD](../../product/prd.md).
- Implementation milestone: M8 O7 in the
  [software implementation plan](../../software/implementation-plan.md) and
  [M8 delivery tracker](./m8-implementation-tracker.md).
- Owning architecture: simulation architecture sections 5.1.1 through 5.1.7.
- Related decisions:
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets)
  aggregate scene composition and
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
  CC0 asset sourcing and distribution.

## Dependencies

- O5 and O6 implementation at `feature/m8-o5-o6-completion`; independent
  acceptance remains external to this implementation PR.
- P1-P4 and O1-O4 contracts inherited through that stacked base.

## In Scope

- Simulator-neutral vegetation geometry, ownership, placement, material,
  collision/protection, and task-effect truth.
- Deterministic integrated front/rear generation and adversarial validation.
- Current-runtime Genesis review portfolios and manifest-bound observations.
- Tests for grounding, clearance effects, role classification, and invalid
  placement.

## Out Of Scope

- Detailed vegetation dynamics, wind/foliage physics, botanical simulation, or
  production perception transfer.
- O8 ordinary imported clutter, O9 neighbourhood context, policy qualification,
  and independent acceptance.

## Contracts And Invariants

- Vegetation compiles through the shared scene geometry vocabulary and stable
  semantic IDs; semantic kinds do not gain private spatial/materialization code.
- Trunk, branch/canopy, and root/task-exclusion truth remain separately
  selectable even when they belong to one vegetation aggregate.
- Bounds are grounded on the owning O1/O5/O6 support and must not
  unintentionally intersect structures, leave their region, or invalidate every
  nominal route.
- Anything touching the conservative task-interaction region is
  `STATIC_COLLIDABLE` or `DYNAMIC_RIGID`; only wholly external content may be
  `KINEMATIC_VISUAL`.
- Invalid required vegetation fails before Genesis with a stable reason.

## Acceptance Scenarios

### Scenario: integrated mature tree changes task clearance

- Given a fixed supported residential site with a reachable front or rear task.
- When a grounded mature tree with separate trunk, canopy/branch, and root
  semantics is compiled.
- Then its declared root or branch envelope changes route, support, base-pose,
  or mast-clearance evidence without silently sealing every nominal access.

### Scenario: external vegetation is visual-only

- Given vegetation wholly outside every normal, fault, recovery, and task
  interaction envelope.
- When the scene is materialized in Genesis.
- Then it renders with stable semantic identity and contributes no rigid
  collision/contact/constraint state.

### Scenario: invalid placement fails closed

- Given a trunk or canopy that floats, leaves its owning region, or intersects a
  building unintentionally.
- When neutral scene validation runs.
- Then generation fails with a stable O7 validation reason before Genesis build.

## Model And Data Work

Not applicable. O7 owns deterministic generated geometry and reviewed runtime
assets, not a learned model or training dataset.

## Required Verification

```bash
just check
just file-size
uv run pytest -q <focused O7 and affected general tests>
just ci-genesis
```

The O7 review command must regenerate actual Genesis shaded, edge, normal,
semantic/member, bounds, collision, and task-overlay views for fixed integrated
front and rear seeds.

## Demonstration Or Evaluation Artifacts

- `artifacts/milestone-8/o7-vegetation/models/o7-tree-model-review-manifest.json`
  binds 49 isolated-tree artifacts covering eight canonical views and six
  render/diagnostic passes.
- `artifacts/milestone-8/o7-vegetation/o7-runtime-review-manifest.json` binds 13
  integrated-site artifacts covering front and rear context in the same six
  passes. The fixed seed-3 review maps 366 collision-disabled
  `KinematicEntity` instances and retains `PENDING_VISUAL_INSPECTION` for the
  independent reviewer.
- The seed-3 front-root case changes the compiled front route while retaining a
  valid nominal access plan. The rear and distant assemblies exercise grounded
  task-relevant and proven-external visual-only placement respectively.

Internal visual QA inspected every final shaded, semantic-ID, collision-role,
normal, edge and world-bounds image after the two-branch debloat. The review
showed grounded roots/trunks, connected branches, complete crowns, distinct
member semantics and coherent integrated placement. This is an implementation
handoff observation, not independent acceptance or physics qualification.

Validation completed on 2026-07-18:

```text
just check                                      PASS
just file-size                                  PASS (existing warnings only)
just check-genesis-lifecycle                    PASS (init=1, scene=1, build=1)
just ci-general-full                            638 passed in 286.06 s
just ci-genesis                                 57 passed, 177 deselected in 101.89 s
  lifecycle: init=1 scene=1 build=1 teardown=1
  assembly=10.336 s build=4.906 s reset=0.540 s render=11.107 s
```

## Documentation Impact

The tracker status remains unaccepted. This task records delivered behavior and
evidence; only an independent review may change O7 acceptance status.

## Open Decisions And Escalation Points

- Missing publication authority for an external immutable asset pack remains an
  explicit external blocker for later imported-asset batches. O7 therefore uses
  deterministic project-owned geometry and carries no stylized external pack.
- Any proposal to weaken collision/protected-object semantics or the task-region
  classifier requires architecture-owner direction.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
