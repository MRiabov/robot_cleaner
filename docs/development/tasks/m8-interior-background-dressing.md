# Agent Task: Add Interior Background Dressing Behind M8 Glazing

Status: Implemented; independent review pending
Owner: Maksym Riabov
Branch: `agent/m8-interior-background-dressing`
Base: `feature/m8-environment-textures` (PR #159)

## Outcome

Transparent exterior windows in representative M8 residential scenes reveal a
plausible, performance-bounded basic room instead of an empty house volume, the
sky, or unrelated geometry beyond the building. The complete visible room depth
includes curtains, floors, ceilings, partition/back walls, lamps, and ordinary
furniture. This is required because a cleaning-head camera can look through a
pane from close range and see the room beyond it. The implementation improves
robot-camera and review imagery without turning M8 into an indoor-navigation
simulator or changing exterior task truth.

In this task, "background noise" means seeded visual background detail. It does
not mean acoustic simulation or sensor-noise modelling.

## Source Requirements

- Product requirement: PRD `ENV-005`, `ENV-009`, and `ENV-010`.
- Implementation milestone: software implementation plan Milestone 8 realistic
  rendering pipeline.
- Owning architecture: simulation architecture sections 5.1.6 and 5.1.7.
- Related decisions:
  [scene composition](../../simulation/scene/ADR.md#0001-scenes-compose-from-aggregates-region-trees-and-asset-leaves)
  and
  [asset sourcing](../../simulation/scene/features/imported-assets/ADR.md#0001-imported-assets-are-curated-cc0-prepared-once-stored-in-r2).

## Dependencies

- M8 `P4` provides the shared runtime mesh, material, catalog, and preparation
  path.
- M8 `O3` and `O4` provide the exterior pane, frame, reveal, projected-window,
  and transparent-glazing geometry that this task dresses from behind.
- PR #159 provides the current professional residential material and transparent
  glazing path. This task follows that PR in the M8 stack.

The subtask must complete before `M8-FINAL`. It is an incremental visual-quality
slice, not a tenth object batch and not permission to postpone visual quality
until a final rendering pass.

## In Scope

- A simulator-neutral, seeded interior-background grammar associated with a
  house, storey, room-facing facade zone, and visible exterior opening.
- Opaque room-shell geometry across the complete camera-visible depth, including
  floors, ceilings, floor/ceiling separation between storeys, and internal or
  opposite walls that terminate front, rear, and side sightlines.
- Low-resolution curtain variants such as open, partly drawn, closed, and tied
  arrangements, with believable attachment and clearance behind the pane.
- At least one hanging or ceiling-lamp family and a bounded basic furniture set:
  tables, chairs, sofas, shelving/bookcases, radiators, and interior plants. A
  fixed room may vary arrangement, but the review portfolio exercises every
  required family from the cleaning-head camera distance.
- Appropriate low-resolution interior wall, ceiling, textile, lamp, and decor
  materials, with bounded lit/dark appearance variation supported by the active
  renderer profile.
- Stable semantic IDs, OpenUSD/sidecar mapping, deterministic selections, LODs,
  provenance, and visual-only interaction roles for the new geometry.
- Focused validation, performance measurements, and actual Genesis review views
  from facade-normal, oblique, robot-height, and cleaning-head cameras.

## Out Of Scope

- Detailed floor-plan variation, staircases, fitted kitchens/bedrooms,
  occupants, traversable indoor environments, or interaction-ready interior
  physics.
- Interior-window cleaning, indoor robot navigation, interior collision truth,
  acoustic background noise, or camera/sensor-noise models.
- Calibrated indoor lighting, ray-traced global illumination, photorealism, or a
  sim-to-real fidelity claim.
- Allowing curtains or decor to alter pane cleanability, exterior approach
  clearance, collision, support, route, or task-oracle outcomes.
- An opaque image pasted onto the glass, a single full-building black box, or a
  separately reconstructed illustration used instead of runtime 3D geometry.

## Contracts And Invariants

- Every review-visible transparent exterior pane either has a plausible bounded
  interior sightline or records a deliberate exterior-to-exterior view such as
  a conservatory. Ordinary house glazing must not expose sky, neighbouring
  buildings, or the opposite facade through an otherwise empty house volume.
- Interior background members are placed behind the interior pane surface with
  positive, validated separation. They do not intersect glass, frames, reveals,
  exterior walls, floors, roofs, or one another unintentionally.
- Floor/ceiling separation is storey-aware. It prevents one transparent opening
  from revealing an undivided multi-storey void and remains coherent with the
  generated facade openings and house levels.
- Curtains are geometry behind the glazing, not a glazing-state alias. Curtain
  state and interior light state may affect RGB, depth, occlusion, and semantic
  observations only as declared by the renderer/sensor profile; pane geometry,
  physical glazing class, exterior cleaning state, and task truth stay stable.
- Every background member is enclosed behind the exterior shell, lies outside
  the conservative exterior `task_interaction_region`, remains at a fixed pose,
  and materializes as an exact kinematic-solver-owned `KinematicEntity`. If
  validation cannot prove that separation, materialization fails closed rather
  than silently omitting collision from reachable geometry.
- Fixed seeds reproduce the same presence, variant, transform, material, light,
  LOD, and semantic selections. Unsupported assets, invalid depth ordering,
  unclosed ordinary-house sightlines, task-region overlap, or profile-budget
  excess fail with stable `M8_INTERIOR_BACKGROUND_*` reasons.
- `ci_fast`, `review`, and `perception_eval` use the same accepted realistic
  catalog with profile-appropriate LODs. Debug fixtures cannot enter accepted
  M8 scenes or evidence.
- The implementation records added entity, triangle, texture-memory, build,
  first-render, steady-render, and peak-memory costs. Numeric budgets are set
  from the measured representative-scene delta rather than guessed here.

## Acceptance Scenarios

### Scenario: Transparent glazing reveals a plausible bounded room background

- Given: a fixed multi-storey residential scene with clear exterior glazing.
- When: the `review` profile renders facade-normal, oblique, robot-height, and
  cleaning-head views through the actual Genesis scene path.
- Then: inspected panes reveal correctly scaled curtains, a complete visible
  room volume, storey-aware floors/ceilings, lamps, and basic furniture across
  the portfolio; ordinary sightlines terminate inside the house; and glass
  remains visibly transparent rather than becoming an opaque backdrop.

### Scenario: Background variation preserves exterior task truth

- Given: two manifests that differ only in seeded curtain, lamp, decor, or
  interior-light selections.
- When: both scenes compile and materialize.
- Then: their declared visual observations may differ, while pane transforms,
  cleanable regions, collision roles outside the background members, routes,
  base poses, target denominators, and expected task outcomes remain identical.

### Scenario: Reject unsafe or visually invalid placement

- Given: a curtain intersecting a pane, a ceiling crossing an opening, an
  unclosed sightline through an ordinary house, or a background member touching
  the exterior task interaction region.
- When: the neutral scene is validated before Genesis materialization.
- Then: compilation fails with a stable `M8_INTERIOR_BACKGROUND_*` reason; it
  does not flatten the member into a texture, move it nondeterministically, or
  materialize it as collision-free reachable geometry.

## Model And Data Work

Not applicable. This task adds deterministic visual geometry, catalog assets,
and rendering variation. It trains no model, supplies no model authority, and
makes no perception-performance claim. Any later use in synthetic training or
evaluation must preserve population splits and record the exact scene,
renderer, asset, and material revisions.

## Required Verification

```bash
just check
just file-size
just check-genesis-lifecycle
```

Additional verification:

- Focused simulator-neutral tests for deterministic generation, placement,
  storey association, sightline closure, stable failures, semantic mapping, and
  unchanged exterior task truth.
- Focused Genesis tests through the shared atlas for materialization role,
  visibility, runtime/sidecar parity, and supported observation channels.
- The M8 development render must use `just render-dispatch`; record the exact
  recipe, seed, profile, scene/renderer digests, setup/build/render time, and
  peak RSS.

## Demonstration Or Evaluation Artifacts

Produce one fixed single-storey and one fixed multi-storey actual-Genesis review
portfolio. Each includes facade-normal, opposing oblique, robot-height, and a
close-to-pane cleaning-head RGB view plus semantic/member-ID, depth, normal,
edge, and world-bounds passes where supported. Include a controlled before/after
comparison with transparent glazing and identical exterior geometry, and a
profile-cost delta report for `ci_fast` and `review`.

The implementing agent inspects every required image at original resolution for
glass transparency, depth ordering, sightline closure, curtain attachment,
floor/ceiling coherence, scale, z-fighting, light leaks, repeated placement,
and unintended exterior/task changes. Independent review remains required
before the subtask can be accepted.

## Implementation Progress (2026-07-18)

Revision `m8-interior-background-v1` now generates complete front and rear room
volumes per storey, curtain variants, ceiling lamps, tables, chairs, sofas,
bookcases, radiators, and plants. The neutral validator owns enclosure,
required-family, sightline-closure, parent, interaction-role, and exterior-shell
separation checks with stable `M8_INTERIOR_BACKGROUND_*` failures. OpenUSD
exports every member with collision disabled, and the actual Genesis review
fails unless every interior runtime object has the exact type
`KinematicEntity`.

The reproducible development portfolios are:

- `artifacts/milestone-8/interior-background/multi-storey/`, seed `202`, profile
  `dublin-raised-basement-terrace`, scene digest
  `5a219cf988a0ffc75f310a3adbb09a0683780b224faa220d35d82e49a802d08c`;
  78 interior entities, 936 triangles, 1,167.471 ms scene build and first step,
  36,612.127 ms camera rendering, and 994,996 KiB peak RSS. Its reachable pane
  demonstrates the seeded closed-curtain occlusion case.
- `artifacts/milestone-8/interior-background/single-storey/`, seed `205`,
  profile `tralee-reference-10`, scene digest
  `9390763d1ca750a21ee314d5a829db446a13c5403202413d5826a37e636f1746`; 48
  interior entities, 576 triangles, 2,165.741 ms scene build and first step,
  33,723.859 ms camera rendering, and 993,796 KiB peak RSS. Its bare reachable
  pane shows the room closure and ceiling lamp through transparent glass.

Both manifests report only `KinematicEntity`, collision disabled, and unchanged
exterior task truth. These are development-render observations, not acceptance
or physics evidence. The controlled before/after cost delta and independent
visual review remain open before BG-1 can be accepted.

## Documentation Impact

- Update the M8 delivery tracker with implementation progress and independent
  review status; do not infer `O3`, `O4`, `O8`, `O9`, or `M8-FINAL` acceptance.
- Update the realistic-rendering capability/profile documentation and catalog
  revisions when implementation ships.
- Update simulation architecture only if implementation changes the visual-only
  materialization or observation-channel contracts documented there.

## Open Decisions And Escalation Points

- Escalate if credible interior backgrounds require a new asset provider,
  license, distribution boundary, or renderer/backend.
- Escalate if a proposed sensor contract needs visual-only geometry to produce
  safety-authoritative collision, contact, or ray results.
- Set numeric complexity and performance limits only after the required fixed-
  scene benchmark; do not enlarge ordinary Genesis CI budgets to absorb the
  feature.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
