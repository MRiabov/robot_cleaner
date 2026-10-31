# The scene build, end to end

How one generated scene becomes a running job: assembly and loading, the
typed data models that cross the edge, and what is deliberately left to other
documents.

## Why a sequence

A scene has to be trusted before it runs. Generation can produce a scene whose
geometry is invalid, export can produce an OpenUSD stage whose sidecar
disagrees with the scene, and loading can produce a mapping that disagrees with
the mapping the episode trace uses later. Each of those is a different owner
with a different fix, so the build is cut into two steps: assembly refuses an
invalid scene, and loading refuses a scene that is not the one that was
registered before it builds it.

The sequence is also what makes a scene reproducible. The steps hand each other
files and typed data models rather than live code, so a scene built last month
can be loaded today and still be the same scene: the manifest, the hash of every
file in the scene artifacts, and the resolved-stage inventory travel with the
scene instead of being recomputed from a seed.

A scene is therefore generated once. Assembly generates, validates, and stores
it; loading and corpus execution read those scene artifacts and never call the
generator again. Where the backend needs a runtime scene of its own, that scene
is a generated file too: created once from the accepted manifest by a recorded
builder revision, written with its own manifest and digest, and loaded from that
digest. The property that matters is that creating the same accepted manifest
twice produces the same digest, and that is a test at generation time, not a
comparison on every execution
([general ADR 04](../../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).

A later step never repairs an earlier one. A scene that fails assembly is not
patched at loading, and a scene that fails validation is never built to see
whether it works anyway.

## Steps

| # | Step | Does | Produces | Document |
| --- | --- | --- | --- | --- |
| 01 | scene assembly stage | generates one scene from a seed and a profile, validates it, and exports its OpenUSD stage, sidecar, and the scene registration that names them | `ResidentialSceneSpec`, `UsdStageSidecar`, `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` | [assembly](01-assembly.md) |
| 02 | scene loading stage | validates the scene artifacts, the revisions, and the requested spawn, then builds the scene, terrain, collision aggregate, and robot in the backend, and returns the semantic-to-runtime mapping | `EnvironmentFactoryValidation`, `ResidentialLoadResult`, `EnvironmentSession` | [loading](02-loading.md) |

## Flow

```text
 seed + profile + grade
          |
          v
   scene assembly stage
   ResidentialSceneGenerator.generate -> ResidentialSceneSpec
   SceneValidator.validate
   write_development_residential_source
          |
          |  scene artifacts: manifest, OpenUSD stage, sidecar,
          |  scene registration
          v
   scene loading stage
   RegisteredEnvironmentFactory.validate
   load_registered_residential_bundle -> ResidentialLoadResult
          |
          v
   EnvironmentSession: reset -> observe -> step / execute
          |
          v
   policy observation binding, episode trace, job record
```

A refusal at any step ends the flow. There is no retry inside the sequence and
no fallback scene behind it.

## Supporting documents

- [the step contracts](io-contracts.md) — the data model on each edge.
- [simulation architecture](../architecture.md) — the contracts these steps sit
  inside.
- [timing](../simulation-loop/timing.md) — simulation time, reset settlement,
  and the two rates.
- [scene](../../simulation/scene/README.md) — what the content of a scene is and
  which scene objects it contains.
- [hardware-definition](../hardware-definition/README.md) — the robot that
  loading places into the scene.
- [assembly tests](testing/01-assembly.md) and
  [loading tests](testing/02-loading.md) — the integration contract of each
  build step.

## What is not here

- **Scene content.** Terrain, house, openings, garden, vegetation, clutter, and
  neighbourhood context belong to the scene nested epic.
- **The robot description.** Links, joints, limits, and the drive and mast
  mechanism belong to hardware-definition.
- **Policy observations and evaluator truth.** Binding a measured runtime state
  snapshot into a policy observation, and holding the job specification away
  from the policy, belong to the policy and evaluation epics.
- **Job accounting.** Which job attempts count, and how job completion is
  scored, belong to policy qualification.
- **Rendering.** A render is a consumer of the OpenUSD stage, not part of the
  build, and no render step is required for a scene to load.
- **The simulation loop.** The sequence ends at the live `EnvironmentSession`.
  [The simulation loop](../simulation-loop/README.md) consumes it and records
  the episode; a step transforms stored data, and the loop is a control cycle.
