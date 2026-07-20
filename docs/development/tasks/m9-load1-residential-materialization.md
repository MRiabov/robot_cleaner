# Agent Task: Materialize An Admitted Residential Source

Status: `[-]` In progress
Owner: Maksym Riabov
Branch: `feature/m9-load1-residential-materialization`
Base: `feature/m9-envf1-residential-source`

## Outcome

`LOAD-1A` consumes one admitted O1--O6 development registration and assembles
its exact OpenUSD stage, one native height-field terrain, role-specific Genesis
entities, and one articulated M3 robot at the manifest-selected qualified spawn
before the sole scene build. It applies the complete declared initial actuator
and zero-velocity state and emits a digest-bound semantic/prim/runtime mapping.

This is the first of two permitted `LOAD-1` delivery PRs. It proves assembly and
initial reset-state plumbing only; controller-backed motion and session adapter
integration remain in `LOAD-1B`.

## Source Requirements

- Implementation milestone: [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff).
- Owning architecture: [OpenUSD and Genesis delivery boundary](../../software/simulation/architecture.md#51-p0-procedural-residential-environment-generation).
- Execution batch: [`LOAD-1`](./m9-implementation-tracker.md#delivery-map).
- Related decisions: [OpenUSD aggregate composition](../../decisions/0004-aggregate-scene-composition.md) and [articulated robot abstraction](../../decisions/0006-genesis-p0-robot-model-and-drive.md).

## Dependencies

- O5/O6 development source from PR #151.
- `ENVF-1` residential registration from the preceding dependent branch/PR.
- Accepted M3-R1/R6 articulated robot and controller revisions.

Merge order: O5/O6, `ENVF-1`, this `LOAD-1A` batch, then `LOAD-1B`.

## In Scope

- Reverify the serialized registration before Genesis materialization.
- Load the exact registered stage without re-export, repair, or fallback.
- Materialize one native terrain and alias terrain-bound road/drive semantics to
  it without adding duplicate rigid geometry.
- Batch static collidable semantic roots into one fixed rigid entity while
  retaining one fixed member link and one independently sampled box/mesh
  geometry per root. Deterministic per-link geometry locators, rather than the
  shared entity identity, own the semantic mapping contract.
- Preserve rigid versus true kinematic-solver entity families before build.
- Add one articulated robot at the admitted spawn and apply the declared
  actuator/base initial state.
- Emit stable semantic-root, geometry-prim, source-locator, runtime-entity,
  runtime-kind, and resolved-geometry mappings.
- Measure the complete development assembly cost and retain the claim boundary.

## Out Of Scope

- Settled support/contact requalification, route execution, controller-backed
  drive/mast smoke, observations, raw traces, task outcomes, or policy behavior.
- O7--O9 external context and imported assets.
- `LOAD-1`, M8, or M9 acceptance.
- Reclassifying or weakening M8 interaction roles to improve build time.

## Contracts And Invariants

- Registration and spawn admission complete before Genesis initialization.
- One registered height field produces exactly one native terrain entity.
- Terrain-bound material regions share that entity and add no rigid geometry.
- Non-terrain `KINEMATIC_VISUAL` content must be an actual kinematic entity and
  never a fixed/collision-disabled rigid entity.
- Static/dynamic collidable content remains in the rigid solver.
- Every batched static semantic retains one exact aggregate member link, one
  geometry, and a unique ordered `::link::member_NNNNNN::geom::000000` runtime
  locator. Fixed-link merging, aggregate entity/link disagreement, or any
  member with zero or multiple runtime geometries fails after build.
- One URDF robot is positioned with the manifest's site-frame XYZ and converted
  XYZW-to-WXYZ quaternion before build.
- Initial actuator positions are keyed by semantic actuator ID. Mast extension
  is distributed across the four accepted telescopic joints; all DOF velocities
  are explicitly zeroed during reset initialization.
- Any mapping, entity name/kind, revision, or spawn disagreement destroys the
  incomplete scene and fails without relocation or repair.

## Acceptance Scenarios

### Scenario: admitted residential source assembles

- Given the `ENVF-1` O1--O6 development registration.
- When `LOAD-1A` materializes the registered default spawn.
- Then one terrain, one robot, the exact role-aware environment, complete reset
  initialization, and a digest-bound runtime mapping are produced.

### Scenario: role or mapping diverges

- Given an admitted sidecar.
- When a visual-only semantic becomes rigid or an entity name/path differs.
- Then the scene is destroyed before it can be returned.

### Scenario: caller requests an unadmitted spawn

- Given a valid source registration.
- When a fabricated spawn ID is requested.
- Then loading fails before Genesis materialization and never relocates.

## Model And Data Work

Not applicable. This is simulator source materialization, not a learned model or
model-ready dataset. `DQA-9` remains open.

## Required Verification

```bash
just check
uv run --locked pytest -n 0 -q tests/genesis/environment/test_residential_load_contract.py
just check-genesis-lifecycle
just prepare-m9-residential-source
just load-m9-residential-source
```

## Demonstration Or Evaluation Artifacts

The untracked development `load-report.json` records exact source, stage,
mapping, terrain, spawn, initial-state and entity-count digests plus build
duration and explicit non-evaluated claims. The pre-integration all-entity
O1--O6 development run produced 425
semantic bindings, 425 unique rigid environment entities, one terrain, one
robot, and a 193.45-second first build. Inspection proved that the admitted
asset closure was empty and the stage contained 422 native boxes and only three
procedural meshes; imported O7/O8 assets were not loaded.

On the source merged through PR #164, a current full rigid rerun exposed that
Genesis collapsed the original single-link aggregate to one scene-scale
collision geometry and one 16-cubed SDF. That invalidated the claimed per-root
geometry locators and made the geometry-count gate fail. The corrected contract
still uses two unique environment entities—one native terrain and one fixed
static aggregate—but retains 493 independently sampled fixed member links and
geometries in the current run. It reaches the reset gate without weakening any
collider; controller evidence remains blocked by the measured reset velocity.
The prior source reduced its 425 bindings and 424 non-terrain static rigid
geometries to the same two-entity boundary.
Its cache-available development runs measured 51.35--75.19 seconds. A
deliberately isolated-cache benchmark measured 205.08 seconds; that cold
benchmark is recorded separately and is not judged against the ordinary
180-second cache-available atlas deadline.

A diagnostic-only partial loader and `just ablate-m9-residential-reset` now
materialize terrain plus an explicit source-ordered static subset. Terrain-only
and the two available O5-neighbourhood members reproduce the reset motion, so
the aggregate members are not the immediate cause. The integrated runtime had
also applied R3 articulation gains to the parked assembly; it now reuses the
accepted R2/O5 `500/50` hold gains. That reduces the terrain-only reset from
`0.207599951 m/s` planar and `0.316010060 rad/s` angular to `0.013345003 m/s`
and `0.102325063 rad/s`, respectively. The planar gate passes, but the angular
gate remains above `0.05 rad/s`.

The remaining failure exposes an upstream state disagreement. The admitted
M8/O5 source declares and rigid-qualifies all-zero actuator positions, whereas
the accepted M3 chassis-travel controller requires `mast.elevation=0.26 rad`
and M9 replaces the source pose during reset. A diagnostic O5 run using the M3
pose remained over the angular limit at `0.070936791 rad/s` and failed intended
wheel support. M9 therefore does not adopt that unqualified source mutation;
the complete pose and exact spawn route back to their M3/M8 owners. These
development measurements are diagnostic artifacts, not LOAD, M8, or M9
acceptance evidence.

## Documentation Impact

The M9 tracker records this active `[-]` `LOAD-1A` development batch, static
batching boundary, and separate cold/warm measurements. Existing architecture
and acceptance criteria are unchanged.

## Open Decisions And Escalation Points

- `LOAD-1B` must retain the cache-available atlas margin while adding bounded
  controller-backed motion and must not weaken collision, support, cleaning, or
  failure envelopes to improve performance.
- M3 and M8 must publish one coherent complete chassis-travel reset state. M9
  must consume that exact independently qualified state and must not translate
  the all-zero M8 pose into the current M3 mobility hold after materialization.
- O7--O9 must prove that external visual context contributes zero rigid-solver
  entities/geometries through this same loader.

## Completion Checklist

- [x] Observable assembly outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes on the final diff.
- [x] Full development assembly report is reproducible.
- [x] Structured fail-closed mapping and spawn errors are used.
- [x] Canonical documentation remains accurate.
- [x] No unrelated M8 or observation/trace work is included.
- [x] PR records dependency order, cold/warm evidence, and claim boundary.
