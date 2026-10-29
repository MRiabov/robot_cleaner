# 0016: Blender Offline Rendering Authority

Status: Rejected; replaced by [0019](0019-blender-optional-renderer.md)
Date: 2026-07-23
Owner: Maksym Riabov
Related requirements: `ENV-009`, `ENV-010`, `ENV-012`, `ROB-005`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: draft spike [#224](https://github.com/MRiabov/robot_cleaner/pull/224);
replacement transfer series pending

## Context

The procedural environment has a simulator-neutral scene model and a generated
OpenUSD delivery boundary, but static visual review is implemented by many
Genesis-specific modules. Those paths separately construct cameras, materials,
diagnostic passes, scenes, and output manifests. Static review therefore pays
Genesis scene-build and kernel-compilation costs even when no physics claim is
being made, and the duplicated implementations can drift.

Draft PR #224 measured a Blender 5.2/Eevee proof of concept over the integrated
O1-O9 stage. It demonstrated reusable USD import, content-addressed `.blend`
caching, multiple aligned passes, transform-only animation, semantic/bounds/
camera/depth checks, and substantially cheaper scene reuse than repeatedly
building Genesis. It did not establish acceptable visual quality: its worker
disabled texture import, ignored authored lighting, used a flat world
background, disabled Eevee shadows, and produced poorly legible views. The
package did contain the O9 `context.*` inventory, so neighbouring houses were
not proven absent; their rendered visibility remains an independent gate.

The project needs one renderer boundary without weakening the distinction
between presentation and simulator evidence. It also needs a bounded extension
seam for possible later online rendering without building a persistent service
before an online consumer or latency target exists.

## Decision Drivers

- One implementation for static cameras, materials, passes, caching, manifests,
  failure accounting, and performance reporting.
- Faster iteration without placing rendering or filesystem work in the Genesis
  step/control hot loop.
- Exact OpenUSD, asset, semantic, terrain, and camera identity across backends.
- Visual parity with Genesis as a floor and deterministic PBR, sky, shadow, and
  glass improvement where Blender supports it.
- No weakening of Genesis physics, motion, contact, sensor, or qualification
  authority.
- A small lifecycle seam for later prepared-scene reuse rather than a speculative
  online service.

## Considered Options

### Retain Genesis for every render

This preserves current acceptance wording and exact simulator camera provenance,
but keeps static presentation coupled to expensive scene construction and leaves
the duplicated review modules in place. Optimizing each static path separately
does not address ownership drift.

### Use Blender only for developer previews

This improves iteration speed but creates two long-lived static render
implementations and requires every authoritative image to be regenerated
through Genesis. The preview path could diverge from the acceptance path while
providing no consolidation benefit.

### Make Blender authoritative for static rendering after one bounded transfer

This uses the existing OpenUSD stage and exact sidecars as the shared delivery
boundary. Blender owns only offline presentation. Genesis continues to create
and validate physical state. A fixed cross-renderer corpus proves package,
camera, bounds, semantics, depth, visibility, and visual quality before the
authority cutover.

### Move all rendering, including live sensor and physics evidence, to Blender

This would require a persistent synchronized state-replay service and a new
temporal authority contract. It would also risk presenting replayed appearance
as evidence of Genesis contact, motion, or sensor state. There is no current
online-rendering consumer or latency requirement to justify that boundary.

## Decision

Select Blender 5.2/Eevee as the authoritative offline renderer for all static
review and DQA source imagery after the complete transfer task and its evidence
are accepted. This is one planned authority change, not an indefinite developer
preview or a later discretionary promotion.

All callers use an abstract offline lifecycle: prepare one immutable render
package, render one or more camera/frame requests, and release it. Blender is
the first subclass/implementation and remains isolated in a subprocess.
Prepared-scene and transform-frame identities form the only future-online
extension seam. This decision adds no persistent worker, listener, application
integration, or online API.

The implementation consolidates existing ownership rather than adding a
parallel Blender stack. Existing OpenUSD exporters, asset catalogs, review
specifications, camera portfolios, artifact contracts, command entry points,
and renderer-independent post-processing are reused or generalised in place.
PR #224 is selectively salvaged for proven mechanics, not cherry-picked as the
production architecture. Once callers and retained artifact readers have
migrated and parity passes, the corresponding Genesis-only static rendering
bodies, duplicate helpers, and benchmark-specific contracts are deleted. Live
Genesis sensor, motion, contact, runtime, and physical-qualification render
paths remain in their current authority.

The canonical neutral scene, asset catalogs, task oracle, robot URDF, height
field, generated OpenUSD stage, sidecar, and source digests remain authoritative.
The render package references those artifacts and may add visual terrain,
presentation materials, the checked-in Irish overcast sky environment, cameras,
and an optional deterministic robot presentation derived from the canonical
URDF.

Blender owns static presentation only. Genesis continues to own:

- reset, stepping, simulation time, controllers, and state generation;
- active collision, contact, support, dynamics, and compliant brush behavior;
- robot motion and raw simulator sensor capture;
- physics and safety measurements used by qualification; and
- evidence whose claim depends on actual Genesis execution.

Static third-person robot sheets may use the derived USD presentation at a basic
level. The robot is excluded by default from environment and DQA sensor-source
packages. Robot motion/contact acceptance still requires Genesis state and
motion evidence.

The authority change occurs only when the fixed parity and performance evidence
passes. Blender failure cannot silently fall back to Genesis for an authoritative
sample. Until the implementation series merges, the existing Genesis acceptance
language remains current.

## Consequences

### Positive

- Static review, integrated M8 rendering, DQA source capture, diagnostics, and
  basic robot presentation share one lifecycle and artifact contract.
- Existing OpenUSD, asset, camera, review, and command ownership is retained,
  while replaced static render bodies and duplicated helper code are removed.
- A scene imports and prepares once, then reuses meshes, materials, images,
  cameras, and cached Blender state across views and frames.
- Blender can use the declared PBR textures, sky environment, deterministic
  sky-reflective glass, and shadows without adding that work to the Genesis hot
  loop. The foundation keeps window rasterization opaque to avoid Eevee alpha
  sorting and stochastic transmission noise; a later quality profile may add
  transmission without changing the renderer contract.
- Future online work can reuse package, prepared-scene, camera, and transform
  identities without changing offline callers.
- Backend failures and performance are measured independently from Genesis
  build/reset/step costs.

### Negative Or Cost

- Product requirements and M8/robot acceptance text must be revised carefully so
  static visual authority does not become physics authority.
- The transfer must update many existing consumers and retained-manifest readers
  in one bounded series; short-term migration complexity is preferred over
  maintaining two permanent rendering implementations.
- A URDF-to-USD visual derivation path is required for basic robot presentation.
- Cross-renderer RGB cannot be compared numerically; promotion requires retained
  human visual review plus structural and geometric parity.
- Blender becomes an external executable requirement for authoritative static
  rendering and its version must be pinned in evidence.
- Historical Genesis render artifacts remain inspectable but cannot satisfy a
  new Blender-authoritative revision.

### Follow-Up Work

- Implement the dependent transfer series in the owning task.
- Close draft PR #224 as superseded after the replacement foundation PR is open.
- Accept this decision and update the PRD, implementation plan, simulation
  architecture, stack, quality standards, M8 tracker, and DQA source contracts
  in the authority-cutover PR.
- Consider a persistent or online renderer only after a named consumer supplies
  latency, synchronization, lifecycle, failure, and deployment requirements.
- Consider richer HDRI/lighting profiles, higher-resolution materials, Cycles,
  or artistic rendering separately from this consolidation.

## Validation And Revisit Trigger

Validate the decision on a fixed three-scene corpus and one basic robot review.
The evidence must prove exact stage/sidecar/camera identities, matching semantic
inventory and world bounds, robust depth landmarks within
`max(0.02 m, 1% of depth)`, visible O9 neighbouring-house semantics, loaded PBR
textures, sky, coherent glass/shadows, aligned nonblank channels, complete
failure accounting, lower total static-suite wall time than Genesis, and peak
RSS below 12 GiB.

Report the 2-second cached-load and 0.3-second 1280x720 warm-p95 targets honestly
as `MET` or `MISSED`; a miss does not authorize altered measurements. Lock the
accepted Blender baseline with a 15% regression budget.

Revisit this decision if Blender cannot preserve required semantics, cameras,
depth, visibility, materials, deterministic regeneration, or the measured
static performance advantage; if a later policy source requires renderer-
specific calibrated optics; or if online rendering needs synchronization that
the prepared-scene/frame-state seam cannot express.
