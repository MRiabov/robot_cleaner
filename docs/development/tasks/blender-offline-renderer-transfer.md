# Agent Task: Unify Static Rendering Behind Blender And OpenUSD

Status: Proposed
Owner: Maksym Riabov
Branch: `docs/blender-offline-renderer-transfer`
Base: `origin/main`

## Outcome

The repository has one offline-rendering boundary for every static review.
Callers submit an immutable OpenUSD render package to a renderer-neutral
interface, and Blender 5.2/Eevee supplies the first implementation. M8 review,
integrated O1-O9 scene, corpus, DQA static-source, diagnostic, and basic robot
presentation commands use that boundary instead of constructing separate
Genesis render scenes.

The transfer is complete only when Blender has passed the fixed parity,
visibility, visual-quality, channel, performance, and failure-accounting gates
in this task. At that point Blender becomes authoritative for static review and
DQA source images without a separate later promotion decision. Until the
implementation and evidence merge, existing Genesis acceptance requirements
remain current.

Genesis remains authoritative for scene reset, stepping, simulation time,
rigid/contact behavior, robot motion, live simulator sensor capture, and state
used by safety or qualification. Blender consumes exact upstream artifacts and
recorded transforms; it never creates scene, task, collision, or physics truth.

## Source Requirements

- Product requirements: [`ENV-009`, `ENV-010`, `ENV-012`, and
  `ROB-005`](../../product/prd.md).
- Implementation milestone: [Milestone 8 in the software implementation
  plan](../../software/implementation-plan.md).
- Owning architecture:
  [Simulation architecture](../../software/simulation/architecture.md),
  especially the OpenUSD delivery and realistic-rendering boundaries.
- Related decisions:
  [hardware-definition ADR 01](../../simulation/hardware-definition/ADR.md#01-the-robot-is-described-in-urdf),
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets),
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2),
  and proposed
  [simulation ADR 01](../../simulation/ADR.md#01-blender-is-not-the-authoritative-static-renderer).

## Dependencies

- Draft PR [#224](https://github.com/MRiabov/robot_cleaner/pull/224) is measured
  spike evidence only. It must not merge as the production abstraction. Close it
  as superseded after the replacement foundation PR is open and links its
  benchmark findings.
- Deliver the implementation as one dependent series:
  1. renderer-neutral contracts, OpenUSD presentation package, Blender backend,
     cache, and representative benchmark;
  2. migration of M8, DQA, diagnostics, and basic robot static consumers; then
  3. authority/documentation cutover, removal of obsolete static Genesis paths,
     direct-render boundary enforcement, and retained acceptance evidence.

## Existing Code Disposition

This transfer is a replacement and consolidation, not permission to build a
second rendering stack beside the first. Before implementation, the foundation
PR must inventory the current symbols and call sites named below. Prefer
editing, moving with history, renaming, or generalising the existing owner over
adding a sibling with the same responsibility. A new module is justified only
for the genuinely new neutral renderer contract, Blender subprocess backend,
or URDF-to-USD presentation compiler.

### Reuse the existing authority

| Existing responsibility | Disposition | Required treatment |
| --- | --- | --- |
| `simulation/openusd/stage.py`, the O1-O9 exporters, and `residential_source.py` | Reuse and extend the current OpenUSD boundary | Compose presentation additions through these existing stage/reference, inventory, bounds, sidecar, and digest facilities. Do not add a separate Blender-specific scene exporter or copy canonical geometry into a second package format. |
| `scripts/qualification/final_scene_assets.py`, asset lock manifests, and the neutral residential prepared-texture catalog | Reuse | Materialise the same reviewed asset closure and consume its content digests. Blender must not introduce a second downloader, asset registry, texture catalog, sky asset, or cache of source assets. Genesis-specific material wrapper objects are not a Blender dependency. |
| `evaluation/evidence/visual_review.py` and `evaluation/evidence/visual_rendering.py` | Extend in place | Preserve review identities, criteria, manifests, and `RuntimeRenderProfile`; generalise only backend-specific fields. Do not create `BlenderVisualReviewV2` or another competing profile hierarchy. |
| `simulation/evaluation/dqa_render_batch.py` and the existing synthesis scene-selection logic | Reuse | Keep deterministic sample, grade, group, shard, seed, and scene identities unchanged. The renderer is a consumer of this plan, not a replacement planner. |
| The canonical robot URDF, robot-description resolver, reviewed environment assets, and `irish-overcast-sky-dome-v1.png` | Reuse exactly | Derive presentation from the authoritative files and record their digests. Do not create a Blender robot model, duplicate the sky image, or fork environment asset identity. |

### Edit, move, or generalise in place

| Existing responsibility | Disposition | Required treatment |
| --- | --- | --- |
| `evaluation/data/render_corpus.py` Genesis-named capture/result models | Generalise and rename in place | Make artifact, capture, failure, and report types renderer-neutral, update every caller in the same series, and preserve an explicit reader/migration path for retained historical manifests. Do not leave the old models active and add parallel Blender result models. |
| `scripts/qualification/render_final_scene.py`, `capture_final_scene_corpus.py`, and `capture_dqa_render_batch.py` | Edit existing commands | Preserve command names, selection semantics, arguments where still valid, output layout, and accounting expectations. Replace their static-render internals with the offline renderer; do not add `render_*_blender.py` sibling commands. |
| `simulation/genesis/environment/review/final_scene.py` | Split by responsibility, then supersede its static renderer | Move the canonical camera portfolio, FOVs, frame writers, semantic previews, contact-sheet logic, and claim boundary into existing renderer-neutral evidence/review owners. Update all callers, then delete the Genesis-specific `render_m8_final_scene` body and any module left with no live responsibility. Do not copy its helpers. |
| The other static review modules under `simulation/genesis/environment/review/`, plus environment asset review and residential preview paths | Convert definitions into neutral review specifications | Preserve scene selection, camera matrices, review IDs, defect inputs, review criteria, and manifest expectations. Move them with history into neutral review owners, call the shared renderer, and remove local camera protocols, scene construction, direct renders, pass saving, digesting, semantic colour, bounds-overlay, and contact-sheet implementations after migration. |
| `simulation/genesis/robot/model/rendering.py` | Split presentation specification from Genesis rendering | Move/reuse `RobotReviewCamera`, pose sets, camera sets, manifest fields, canonical URDF resolution, and review identities. Replace only the static Genesis rendering bodies with the neutral request plus derived USD presentation. Live articulation, motion, support, contact, and sensor evidence remain Genesis-owned. |
| Common normal, edge, semantic-preview, bounds, image-write, digest, and contact-sheet helpers repeated across static modules | Consolidate once | Select the existing implementation that best matches the current artifact contract, move it to the narrowest neutral evidence owner, update all consumers, and delete the duplicates in the same migration series. Do not create Blender-specific copies of renderer-independent post-processing. |
| Shared semantic normalisation and artifact descriptors currently embedded in Genesis corpus capture | Generalise narrowly | Move only renderer-independent identity/accounting code into the existing neutral evaluation/data boundary. Keep actual Genesis sensor and physics capture code in its Genesis owner. |

Where a public or retained artifact name changes, prefer a bounded
serialization migration or deprecated import alias that is removed within this
transfer series. Do not maintain two live implementations to avoid updating
callers.

### Selectively salvage the PR 224 spike

Draft PR #224 is not cherry-picked wholesale. Its host/worker subprocess
validation, timeout handling, content-addressed cache-key design, camera-matrix
conversion, deterministic pose variants, sample-accounting validation,
mesh/material/image digest sharing, one-scene/one-camera reuse, multi-pass
extraction, depth-landmark checks, timing/resource aggregation, and
transform-only frame updates are candidate implementation material.

The following spike structures are superseded by the production design and
must not survive as a parallel production API:

- benchmark-specific `BlenderBenchmark*` and `BlenderWorkerResult` contracts;
- milestone-coded production script or worker names;
- `blender_render_package.py` as a second OpenUSD exporter/composer;
- the benchmark CLI as the renderer entry point; and
- the visually defective defaults that disabled texture import, ignored
  authored lighting, used a flat world, or disabled shadows.

The benchmark remains only a thin consumer of the shared renderer and generic
result contract. Close PR #224 as superseded once the replacement foundation
exists and links the measurements it retained.

### Delete only what the transfer actually replaces

After all consumers have migrated and the parity gates pass, delete:

- Genesis-specific static scene construction and `camera.render()` bodies for
  M8/O1-O9, DQA static source, defect/diagnostic review, residential previews,
  and basic third-person robot sheets;
- duplicated static camera protocols and renderer-independent pass, artifact,
  digest, semantic-preview, overlay, and contact-sheet helpers;
- obsolete Genesis-specific static result types and compatibility aliases whose
  retained-manifest migration has completed; and
- any benchmark-only package, production contract, worker, or command that
  duplicates the shared renderer.

Deletion is gated by zero remaining migrated call sites, focused artifact
compatibility tests, accepted parity evidence, and the direct-render boundary
test. Each migration PR must name the symbols it removed; moving callers while
leaving the former implementation available is incomplete.

Do not delete or route through Blender the Genesis paths whose claims require
live simulator state: runtime adapter and robot-atlas rendering, raw sensor
capture, motion/contact/elastic evidence, spawn and physical qualification, or
geometry-parity fixtures. The projected-bounds model-review renderer may remain
as an explicitly debug-only non-3D diagnostic, but it cannot enter the
authoritative offline path. Genesis panorama composition may remain only for
retained Genesis visual diagnostics; Blender consumes the canonical sky asset
directly.

## In Scope

- A renderer-neutral, typed offline lifecycle and a Blender subprocess backend.
- One referenced OpenUSD presentation package for procedural environments,
  exact visual terrain, materials, assets, lighting, cameras, semantic identity,
  and optional derived robot presentation.
- Migration of all repository static-review commands, including O1-O9 isolated
  and integrated portfolios, defect/diagnostic reviews, corpus and DQA static
  captures, and basic third-person robot sheets.
- Correct PBR texture loading, authored imported-asset materials, UV scale,
  deterministic opaque sky-reflective glass, Eevee shadows, and the checked-in
  Irish overcast sky dome. The foundation deliberately avoids alpha-blended or
  stochastic window transmission; future quality profiles may add it behind the
  same material contract.
- RGB, metric depth, view-normal, stable semantic-instance, and material-ID
  channels, plus derived semantic, edge, bounds, and requested collision-proxy
  review images.
- Content-addressed Blender preparation/cache reuse, complete failure
  accounting, resource/timing reports, and the fixed parity and performance
  evaluations.
- Canonical documentation and CI ownership changes required by the authority
  cutover.

## Out Of Scope

- A persistent Blender process, socket service, online renderer, viewer, or
  main-application integration.
- Cycles, a new artistic lighting pack, calibrated optics/weather, synthetic
  sim-to-real claims, or higher-resolution asset acquisition.
- Blender physics, collision/contact evaluation, robot actuation, Genesis state
  generation, or task-oracle generation.
- Replacing the canonical robot URDF with USD or claiming that a derived robot
  presentation layer proves articulation, contact, compliant-brush, or motion
  behavior.
- Rendering the robot into DQA or robot-mounted policy-source images. Basic
  robot presentation is opt-in and third-person only.
- Changing M8, DQA, policy, or model acceptance before the complete transfer
  series and its required evidence pass.

## Contracts And Invariants

### Renderer lifecycle

The renderer-neutral boundary exposes:

- `RenderScenePackage`: root USD stage, sidecar, asset closure, presentation
  layers, source and generated digests, render profile, and lighting identity;
- `RenderCamera`: camera-to-world matrix, intrinsics, resolution, and near/far
  clipping planes;
- `RenderFrameState`: deterministic frame identity plus semantic transform and
  visibility overrides; a static request contains one frame;
- `OfflineRenderRequest`: package, cameras, frames, output passes, profile, and
  exact requested sample identities;
- `OfflineRenderResult`: complete sample success/failure accounting, artifact
  identities, backend revisions, timings, memory, and scene counts; and
- `RendererCapabilities`: supported profiles, passes, frame sequences, caching,
  and lifecycle behavior.

`OfflineRenderer` owns `prepare`, `render`, and `release`. The
`BlenderOfflineRenderer` implementation launches a background Blender process
and communicates through strict JSON files. Project application code must not
import `bpy`.

The prepared-scene reference and frame-state contract are the only extension
seam reserved for a future online renderer. This task adds no persistent worker
or speculative online API.

### Source and authority

- The neutral scene, asset catalogs, task oracle, canonical URDF, generated USD,
  versioned sidecar, and exact height field remain upstream authorities.
- The presentation package references canonical USD instead of copying source
  meshes. It may add the exact visual terrain, presentation materials, lighting,
  cameras, and a derived robot layer.
- Every materialized semantic object retains one stable semantic root. Blender
  object names, import order, pass indexes, cache paths, or datablock identity
  never escape as semantic truth.
- A digest, inventory, material, texture, camera, transform, bounds, or required
  channel disagreement fails before an artifact can satisfy review.
- Blender failure never silently falls back to Genesis for authoritative output.
  A separately invoked Genesis comparison remains diagnostic only.
- Historical Genesis artifacts remain inspectable but do not satisfy newly
  generated v2 static-render evidence after the authority cutover.

### Visual presentation

- PBR textures are resolved from the verified asset closure. Diffuse channels
  use sRGB; roughness, normal, displacement, metallic, opacity, and other
  non-colour channels use their declared linear interpretation.
- Imported GLB assets retain authored material slots. Procedural presentation
  bindings apply only to procedural geometry and must reach the intended
  renderable descendants.
- The existing 2:1 `irish-overcast-sky-dome-v1.png` is the initial Blender
  environment. Its digest, world orientation, strength, and associated
  deterministic review lights are part of the render-profile identity. The
  sky dome is presentation, not geometry or environment truth.
- O9 surrounding houses are not presumed absent. Package inventory and rendered
  visibility are independent checks: the former proves every expected
  `context.*` root exists; the latter proves required overview cameras contain
  non-zero neighbouring-building semantic pixels and recognisable street
  context.
- One Eevee evaluation supplies RGB, metric depth, view normals, semantic
  instances, and material IDs. Semantic previews, edges, and projected bounds
  are deterministic post-processing. A collision-proxy view is a separately
  labelled authored-proxy diagnostic and cannot prove Genesis collision
  participation.
- RGB is inspected, not compared numerically across renderers. Camera matrices,
  bounds, semantics, and robust depth landmarks are numeric parity evidence.

### Basic robot presentation

- A deterministic URDF-to-USD presentation compiler reads canonical visual
  boxes, cylinders, colours, link hierarchy, and supplied joint positions.
- The package records the URDF digest and compiler revision. Link roots and
  joint transforms retain stable URDF identities.
- Collision primitives may appear in an optional diagnostic layer but do not
  establish active collision, contact, inertia, controller, or solver behavior.
- Environment and DQA packages default to `include_robot=false`. Only explicit
  external static-review requests include the derived robot presentation.
- Genesis remains responsible for the accepted start/intermediate/stop motion,
  wheel-ground movement, mast articulation, support, collision, and
  brush-contact evidence required by `ROB-005`.

### Performance and failure accounting

- Import and prepare one scene once per package digest. Reuse it across every
  camera and frame.
- Share matching mesh datablocks, materials, shader graphs, and images by
  content digest. Reuse one camera and apply transform-only frame updates.
- Perform no per-frame USD traversal, scene reconstruction, texture/material
  construction, or geometry allocation.
- Store a content-addressed compressed `.blend` cache keyed by the complete
  source/presentation closure, Blender version, backend revision, and render
  profile.
- Measure process startup, USD composition/import, preparation, cache
  write/load, first and warm renders, pass extraction, file writes, video
  encoding, peak RSS, triangles, objects, meshes, instances, materials, images,
  and cache bytes separately.
- Preserve every requested sample as exactly one success or one structured
  failure. Timeouts, crashes, invalid output, missing assets, unsupported
  features, and partial writes are failures, not dropped samples.

## Acceptance Scenarios

### Scenario: Complete textured O1-O9 static review

- Given the canonical seed `811`, `dublin-street-close`, 3-degree scene with its
  exact stage, sidecar, terrain, materials, O7/O8 assets, and O9 context,
- When the Blender backend renders the canonical M8 camera portfolio,
- Then all required channels are nonblank and aligned, declared PBR textures are
  loaded, the overcast sky is visible, shadows and glass are coherent, the
  source inventory and bounds agree, and the required O9 overview visibly
  contains neighbouring-house semantics.

### Scenario: DQA static source excludes the robot

- Given a DQA request containing calibrated lot-local cameras,
- When the same prepared scene renders its requested samples,
- Then RGB/depth plus physically separate semantic/normal truth preserve the
  existing sample and reconstruction-group identities, the robot is absent,
  and every requested sample is retained as a capture or failure.

### Scenario: Basic third-person robot review

- Given the canonical URDF digest and declared parked or articulation pose,
- When an explicit robot presentation request is rendered,
- Then visible link inventory, transforms, materials, bounds, scale, and
  optional collision-proxy overlay agree with the URDF-derived package, while
  the result states that motion/contact behavior is not evaluated.

### Scenario: Source or renderer disagreement fails closed

- Given a stale texture, missing semantic root, altered stage member,
  unsupported pass, camera disagreement, Blender crash, or partial result,
- When the host validates the package or worker result,
- Then the affected sample receives a structured failure, no authoritative
  artifact is published, and Genesis fallback is not attempted.

### Scenario: Static rendering is no longer scattered

- Given the complete repository static-review command inventory,
- When the architecture boundary test inspects production imports and direct
  render calls,
- Then every static command reaches the shared offline-render service and direct
  Genesis `camera.render()` remains only in allowlisted live sensor,
  physics/contact, motion, qualification, viewer, or runtime code.

### Scenario: Blender is measurably preferable for the static workload

- Given identical three-scene, camera, resolution, pass, and output-write
  workloads in Genesis and Blender,
- When cold and warm runs execute on the named reference platform,
- Then Blender has lower complete static-suite wall time, peak RSS remains below
  12 GiB, and the report marks the 2-second cached-load and 0.3-second 1280x720
  warm-p95 targets as `MET` or `MISSED` without falsifying the measurement.
  The accepted Blender baseline becomes a 15% regression budget.

## Model And Data Work

No model is introduced or changed. Blender outputs become candidate M8/DQA
source artifacts, but this task does not claim data adequacy, label quality,
dataset acceptance, perception capability, policy effect, or autonomous
completion improvement. Existing DQA gates retain those responsibilities and
must reject stale renderer, scene, camera, label, or source revisions.

## Required Verification

```bash
just development-dispatch 'just check'
```

Additional verification:

- Focused simulator-neutral contract, OpenUSD, cache, camera, accounting,
  URDF-presentation, orchestration, and static-boundary tests through
  `just development-dispatch`.
- One bounded Blender integration smoke proving textures, sky, aligned channels,
  semantic mapping, cache hit/miss, scene reuse, robot exclusion, basic robot
  presentation, failure cleanup, and nonblank output.
- The fixed three-scene visual-parity and performance workload through
  `just render-dispatch`; use explicit local mode only for the named Intel UHD
  benchmark and otherwise use the configured remote policy.
- Open every retained parity RGB image at original resolution and record the
  visual checklist result. Render success, image statistics, or digests alone
  cannot approve visual quality.
- Canonical GitHub CI remains merge authority.

Long render and benchmark jobs must use the configured 3-5 minute progress
monitor rather than continuous polling.

## Demonstration Or Evaluation Artifacts

- One backend-neutral JSON report for the canonical three-scene comparison,
  including source/backend revisions, parity results, visibility results,
  complete sample accounting, performance timings, peak RSS, and scene counts.
- Retained original-resolution RGB plus aligned depth, normal, semantic, and
  material outputs for the canonical camera of each scene.
- One O9 context view demonstrating visible neighbouring houses and street
  context.
- One basic third-person robot review sheet with its URDF/package digests and
  non-physics claim boundary.
- The existing transform-only fly-through/object-motion benchmark may remain an
  offline lifecycle demonstration, but it makes no Genesis-physics claim.

## Documentation Impact

When the implementation and evidence are ready to merge:

- accept
  [simulation ADR 01](../../simulation/ADR.md#01-blender-is-not-the-authoritative-static-renderer);
- update the PRD, implementation plan, simulation architecture, software stack,
  quality standards, M8 tracker, M9/DQA source contracts, developer-compute
  runbook, and affected command documentation;
- separate Genesis build/reset/step authority from Blender preparation/render
  authority in every performance and acceptance statement; and
- preserve current M8 recovery truth: renderer migration alone does not accept
  any O1-O9 batch, `ENV-012`, M8-FINAL, DQA gate, or model/policy capability.

## Open Decisions And Escalation Points

No product decision remains open for the initial transfer: Blender authority,
repository-wide static-review scope, basic opt-in robot presentation, the
overcast sky dome, Eevee, and lifecycle-only future-online seam are selected.

Stop and request direction if implementation would require a new renderer
service/deployment boundary, Cycles or another major backend, new licensed
assets, a change to task or physics truth, robot self-rendering in policy
sources, or weaker Genesis motion/contact evidence.

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration and comparison evidence is reproducible.
- [ ] Structured faults and rejection reasons are used.
- [ ] Every static-review command uses the shared renderer boundary.
- [ ] The disposition inventory is satisfied: authoritative inputs are reused,
      existing consumers are edited, shared helpers are consolidated, and every
      superseded implementation has a named deletion or justified retention.
- [ ] No benchmark-specific production contract, Blender-specific OpenUSD
      exporter, duplicate asset catalog, or parallel `*_blender` command
      remains.
- [ ] Direct Genesis static rendering remains only in the documented live-state
      allowlist, enforced by the boundary test.
- [ ] Blender is authoritative only after the parity and performance gates pass.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring, online service, or deferred P2 work is included.
- [ ] PR descriptions identify merge order, validation, artifacts, deferred
      work, and reviewer focus.
