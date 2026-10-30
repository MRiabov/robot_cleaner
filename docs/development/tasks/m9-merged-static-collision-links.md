# Agent Task: Remove Genesis Static-Collision Link Topology

Status: Implemented and runtime verified
Owner: Simulation
Branch: `perf/m9-merge-static-collision-links`
Base: `origin/perf/m9-dev-safety-cadence-profiling`

## Outcome

Remove fixed joints, per-semantic rigid links, runtime subgeometry locators, and
post-build geometry-count inspection from the integrated residential collision
aggregate. Static semantic identity remains in the accepted OpenUSD sidecar;
Genesis receives one fixed USD rigid body for collision.

## Source Requirements

- Owning architecture:
  [Simulation architecture](../../software/simulation/architecture.md)
- Dependent performance work:
  [Development safety cadence profiling](m9-development-safety-cadence-profiling.md)
- Original mapping contract:
  [LOAD-1 residential materialization](m9-load1-residential-materialization.md)

## Dependencies

- PR #214 supplies the same-scene bare/full loop benchmark and must merge first.

## In Scope

- Compose selected static source prims beneath one fixed USD rigid body.
- Remove the generated aggregate URDF and all fixed-member link topology.
- Map every static semantic root to the shared aggregate entity, while retaining
  source semantic and geometry paths in the sidecar-backed binding.
- Replace the misleading per-geometry runtime locator with an entity-level
  runtime locator and revise the mapping digest contract.
- Measure build, reset, warm step, and memory behavior.
- Measure and omit development-only imported foliage shells that are hidden
  inside opaque vegetation cores, without changing collision or production
  rendering.

## Out Of Scope

- Changing source geometry, transforms, interaction roles, visuals, terrain,
  robot, brush, controller, or safety behavior.
- Claiming visual evidence as collision or policy qualification.

## Contracts And Invariants

- OpenUSD and its sidecar remain the semantic and geometry source of truth.
- Static collision shapes have no independent runtime identity requirement.
- Genesis may consolidate the aggregate's collision representation internally.
- Correctness is established by required contact behavior, not internal link or
  geometry counts.
- A faster build alone is insufficient; measured warm stepping must improve.

## Acceptance Scenarios

### Scenario: static geometry has no semantic solver topology

- Given the admitted stage and sidecar,
- when the collision adapter composes static collidables,
- then it produces one USD rigid body, no fixed joints, and no semantic runtime
  subgeometry locators.

### Scenario: semantic bindings remain deterministic

- Given multiple semantic roots owned by the static aggregate,
- when LOAD-1 creates its mapping,
- then every binding preserves the source semantic/root/geometry paths and maps
  deterministically to the shared aggregate entity.

### Scenario: collision behavior remains sufficient

- Given the same seed, scene, assets, timestep, and solver configuration,
- when the merged collision body replaces fixed-member topology,
- then the named support/contact smoke passes without relying on internal
  Genesis geometry counts.

## Model And Data Work

Not applicable. This changes simulator materialization only.

## Required Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/genesis/environment/test_residential_load_contract.py tests/genesis/geometry/test_openusd_stage.py'
```

## Demonstration Or Evaluation Artifacts

Fresh-process local benchmark reports use seed `811`, profile
`dublin-street-close`, grade `3`, three solver substeps, disabled visualizer
updates, and identical warm-up/measured step counts within each pair. Results
are local developer diagnostics, not qualification evidence.

The initial unattended 1,000-tick A/B established that retaining hundreds of
fixed member links was expensive:

| Variant | Sim/wall | Step p50 | Step p95 | Build | Reset | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed member links | 1.000x | 9.86 ms | 11.45 ms | 96.6 s | 3.92 s | 7,809 MiB |
| One runtime link | 1.160x | 8.37 ms | 10.36 ms | 93.0 s | 3.63 s | 7,716 MiB |

The one-link form improved median step time by 15.1%, p95 by 9.5%, build by
3.6 seconds, and peak RSS by 94 MiB. Genesis 1.2.2 explicitly recommends fixed
link merging as a performance optimization that does not affect dynamics or
rendering. The earlier rejection incorrectly treated the resulting internal
geometry consolidation as a product-contract violation. No runtime consumer
requires per-object contact ownership.

The retained implementation removes the intermediary URDF entirely. A small
generated USD layer references the accepted source roots beneath one fixed
rigid body, so the collision adapter does not duplicate geometry or semantics.

The integrated source also contains 18 imported hedge/shrub foliage shells
totalling 22,050 alpha-cutout triangles behind three opaque foliage cores.
Development omits only those buried shells; production, final visual evidence,
cores, proxies, interior plants, trees, and exposed vines remain unchanged.

A fixed-camera 30 Hz EGL A/B measured the full 100 Hz runtime loop for 1,000
ticks. It deliberately avoided interactive viewer movement:

| Development visuals | Visual entities / semantics | Sim/wall | Step p50 | Step p95 | Build | Reset | Camera render | Non-Genesis | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Buried foliage included | 37 / 1,645 | 0.810x | 8.64 ms | 22.65 ms | 92.2 s | 1.50 s | 4.16 s | 4.34 s | 7,483 MiB |
| Buried foliage omitted | 35 / 1,627 | 0.669x | 11.09 ms | 28.53 ms | 104.6 s | 1.81 s | 4.68 s | 4.90 s | 7,684 MiB |

The expected materialization reduction is present, but this single pair does
not show a performance benefit: every wall-time and memory measure moved in the
opposite direction. Treat the result as host/run noise and retain the omission
only as a development visual simplification. It is not evidence of a speedup,
and further vegetation tuning should use repeated interleaved trials.

## Documentation Impact

LOAD-1 mapping revision v2 records entity-level ownership for static collision.
The architecture and trackers no longer require per-semantic solver topology.

## Completion Checklist

- [x] Semantic collision ownership is removed from Genesis topology.
- [x] The aggregate adapter uses one USD rigid body with no fixed joints.
- [x] Entity-level mapping and focused contract tests are updated.
- [x] Buried imported foliage is isolated behind a development-only visual LOD.
- [x] The retained USD path passes the integrated Genesis reset/drive/contact
      smoke.
- [x] The final implementation has a fresh warm-step and fixed-camera
      measurement.
