# Agent Task: Measure Merged Genesis Static-Collision Links

Status: Rejected after runtime validation
Owner: Simulation
Branch: `perf/m9-merge-static-collision-links`
Base: `origin/perf/m9-dev-safety-cadence-profiling`

## Outcome

Determine whether Genesis 1.2.2 fixed-link merging materially improves the
full O1--O9 development scene's physics rate while preserving all authored
static collision geometries. Retain the change only with runtime-role,
collision-geometry, mapping, and focused physics validation.

## Source Requirements

- Owning architecture: [Simulation architecture](../../software/simulation/architecture.md)
- Dependent performance work: [Development safety cadence profiling](m9-development-safety-cadence-profiling.md)
- Original mapping contract: [LOAD-1 residential materialization](m9-load1-residential-materialization.md)

## Dependencies

- PR #214 supplies the same-scene bare/full loop benchmark and must merge first.

## In Scope

- Compare `merge_fixed_links=False` and `True` for the generated static-only
  aggregate URDF.
- Preserve the exact 503 authored collision geometries and their transforms.
- If retained, replace per-member link locators with deterministic root-link
  geometry locators and revise the runtime mapping contract.
- Record rigid entity, link, geometry, build, reset, step, and memory evidence.

## Out Of Scope

- Removing, merging, simplifying, or reclassifying collision geometry.
- Changing timestep, solver substeps, interaction roles, visuals, robot, brush,
  controller, or safety behavior.
- Claiming visual evidence as collision or policy qualification.

## Contracts And Invariants

- The experiment uses the full-physics scene and the pinned Genesis 1.2.2
  importer.
- Fixed-link merging may eliminate fixed joints and links only. Every source
  collidable remains one Genesis rigid geometry with the same transform.
- Semantic mappings remain unique and deterministic. A retained locator-format
  change requires a new mapping revision and downstream contract updates.
- A faster build alone is insufficient; measured warm stepping must improve.

## Acceptance Scenarios

### Scenario: merged links reduce hot-loop cost

- Given the same seed, scene, assets, timestep, substeps, visualizer mode,
  warm-up, and measured step count,
- when the only materialization difference is fixed-link merging,
- then the report shows one aggregate link, 503 aggregate collision geometries,
  unchanged runtime roles, and a reproducible step-time improvement.

### Scenario: geometry or mapping diverges

- Given merged import output,
- when geometry count, transform ownership, or semantic locator uniqueness
  differs from the unmerged contract,
- then the optimization is rejected rather than weakening collision evidence.

## Model And Data Work

Not applicable. This experiment changes simulator materialization only.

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

### Result

The first interactive 100-tick probe was contaminated by operator camera
movement and is retained only as a warning against short interactive timing.
The decision run used the normal hardware GLX display without interaction, 100
warm-up ticks, and 1,000 measured ticks:

| Variant | Sim/wall | Step p50 | Step p95 | Build | Reset | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unmerged control | 1.000x | 9.86 ms | 11.45 ms | 96.6 s | 3.92 s | 7,809 MiB |
| Merged fixed links | 1.160x | 8.37 ms | 10.36 ms | 93.0 s | 3.63 s | 7,716 MiB |

Fixed-link merging improves median step time by 15.1%, improves p95 by 9.5%,
reduces build by 3.6 seconds, and reduces peak RSS by 94 MiB in the decision
pair. The bare physics loop exceeds the `0.95x` warm-physics target.

The required post-build runtime check nevertheless rejects the optimization:
Genesis materialized the 498 authored aggregate members as one root link with
only one runtime collision geometry. The speedup therefore comes from
collapsing the collision representation, not merely eliminating fixed-link
bookkeeping. That destroys per-semantic collision ownership and applies the
runtime SDF budget to a scene-scale geometry. Production retains
`merge_fixed_links=False`.

Inspecting the URDF parser alone was insufficient: it initially retains each
collision record, but the later rigid-entity materialization consolidates the
merged link. The existing per-member link/geometry mapping contract and runtime
mapping revision remain unchanged.

## Documentation Impact

The existing LOAD-1 and execution-tracker contracts remain correct. The source
comment now records the runtime-observed consolidation behavior that requires
`merge_fixed_links=False`.

## Open Decisions And Escalation Points

None. Reducing collision geometry now requires a separately authorized proxy or
spatial-partition design with contact and semantic-mapping evidence; fixed-link
merging cannot provide that optimization transparently.

## Completion Checklist

- [x] Observable performance outcome is measured without display interference.
- [x] Runtime geometry divergence is detected and the optimization is rejected.
- [x] Required demonstration evidence is reproducible.
- [x] Canonical documentation records the final decision.
- [x] No collision geometry or role is weakened.
