# Agent Task: Blender/OpenUSD M8 Rendering Proof Of Concept

Status: Implemented development proof; benchmark results are not milestone evidence
Owner: M8 development tooling
Branch: `feature/blender-openusd-benchmark`
Base: `origin/main`

## Outcome

Provide one reproducible command that composes the exact neutral O1--O9 M8
environment into a renderer-only OpenUSD package, imports and prepares it once
in Blender, reuses that scene for static views and transform-only animation,
and writes a machine-readable performance and parity report.

The proof answers whether Blender is a practical development renderer. It does
not change the renderer that owns M8 or DQA acceptance.

## Source Requirements

- Product requirement: [P0 product requirements](../../product/prd.md)
- Implementation milestone: [M8 delivery tracker](m8-implementation-tracker.md)
- Owning architecture: [simulation architecture](../../software/simulation/architecture.md)
- Related decisions: [aggregate scene composition](../../decisions/0004-aggregate-scene-composition.md)

## Dependencies

- The neutral residential scene and exact final terrain materialization.
- The O1--O9 OpenUSD stage and semantic sidecar.
- The prepared M8 residential texture, O7 vegetation, and O8 object catalogs.
- Blender 5.2 with the Eevee renderer for the first measured platform.

## In Scope

- A host benchmark command and isolated Blender worker.
- A renderer-only OpenUSD layer referencing the canonical environment stage.
- Exact height-field terrain geometry and prepared M8 PBR bindings.
- Cold USD import, content-addressed `.blend` cache, and warm scene reuse.
- Ten static camera groups with one or five deterministic variants.
- One offline 30 FPS camera fly-through with gate, window, clutter, and foliage
  transforms where matching semantic objects exist.
- RGB plus depth, normal, and semantic object-index outputs from one Eevee scene
  evaluation per static view.
- JSON performance, identity, accounting, parity, reuse, and memory evidence.

## Out Of Scope

- Application integration or a public renderer API.
- Genesis texture removal or Genesis performance changes.
- Physics, contact, collision, dynamics, navigation, cleaning, policy, M8
  acceptance, DQA acceptance, or qualification evidence.
- Cross-renderer RGB equality. RGB output is retained for human inspection only.
- Genesis state replay, authoritative data capture, or renderer promotion.

## Contracts And Invariants

- The presentation stage references the canonical O9 stage; it does not copy or
  repair canonical geometry.
- Terrain vertices derive directly from the exact integral height samples and
  their recorded horizontal and vertical metre scales.
- Semantic IDs, source-stage and sidecar digests, source bounds, material and
  asset digests, camera matrices, Blender revision, and worker revision are
  recorded.
- Matching mesh, material, and image content is shared during the one-time
  Blender preparation step. No USD, mesh, or material reconstruction occurs
  between views or frames.
- The camera object is reused. Animation changes transforms only, and frame zero
  restores the static scene.
- Cold import/preparation and cached load are measured separately. Render,
  retained RGB write, render-pass write, frame write, and video encode fields
  remain separate where Blender exposes separate timing boundaries.
- Missing inputs, missing semantic roots, incomplete output, duplicate result
  accounting, and Blender failure fail the command rather than shrinking the
  denominator.
- The 2 second build and 0.3 second p95-render expectations are report-only
  `MET` or `MISSED` observations.

## Benchmark Workloads

`smoke` renders seed `811`, profile `dublin-street-close`, grade `3`, ten static
views, and a 30-frame video.

`representative` renders the canonical scene plus the lowest-ordinal fixed
`dublin-raised-basement-terrace` and `tralee-mature-tree-gravel` plan entries.
Each scene renders ten groups times five variants, and the canonical scene also
renders a 120-frame video.

`full` selects 20 exact scenes: the canonical scene, the first plan entry for
six fixed Dublin profiles, six fixed Tralee profiles, and all seven rear-access
profiles. It renders 50 views per scene. This shape is supported but is not a
proof-of-concept PR gate.

## Acceptance Scenarios

### Scenario: cached scene renders a complete bounded workload

- Given an exact package with every locked local input present;
- When the host starts a cold preparation worker and a fresh cached-render worker;
- Then semantic inventory and bounds agree, every requested camera has exactly
  one result, robust interior depth landmarks agree within
  `max(0.02 m, 1% of reference depth)`, and the JSON report accounts for all
  requested renders.

### Scenario: worker or input failure

- Given a missing source input, Blender executable, semantic root, pass output,
  result file, or non-zero Blender process;
- When the benchmark runs;
- Then it terminates with a named error and does not emit a successful aggregate.

## Required Verification

```bash
just development-dispatch 'uv run --locked pytest -q tests/general/evaluation/test_blender_openusd_benchmark.py'
just development-dispatch 'uv run --locked pytest -q tests/rendering/test_blender_openusd_benchmark.py'
just development-dispatch 'just check'
just render-dispatch render-benchmark-blender-openusd artifacts/performance/blender-openusd-m8-smoke 'smoke artifacts/performance/blender-openusd-m8-smoke 640 360 8 1 1 false true' local
```

The representative proof uses the same dispatched recipe with preset
`representative`, 960 by 540 output, 32 samples, three scenes, and 120 video
frames.

## Demonstration Or Evaluation Artifacts

The output root contains `blender-openusd-benchmark.json`, per-scene package and
worker records, retained static RGB and OpenEXR passes, one MP4 when video is
enabled, and a content-addressed ignored `.blend` cache. Generated artifacts and
caches are never committed.

Human review opens retained RGB outputs and checks missing geometry,
orientation, grounding, material and transparency behavior, clipping, and
composition. Numeric RGB comparison is explicitly absent.

## Representative Proof Observation

The 2026-07-22 local Blender 5.2 proof at 960 by 540 and 32 samples completed
all three scenes, all 150 static renders, and the canonical 120-frame video.
All semantic inventories, source and cached bounds, camera matrices, and robust
depth landmarks passed parity. The four named motion categories were each
represented by exactly one transform root, and video frame zero had zero camera
or object transform mismatches.
The aggregate cold import/preparation p50 and p95 were 1.614 and 5.100 seconds,
warm render p50 and p95 were 1.227 and 1.411 seconds, and peak RSS was
1,033,666,560 bytes. Both report-only performance expectations were therefore
`MISSED` on the named laptop platform.

Human RGB review confirmed the dressed geometry, grounding, prepared terrain
surface, and deterministic fly-through. It also found heavily occluded or dark
canonical rear/frontage views and predominantly parameter-material facade
surfaces. Those findings make the output unsuitable as visual-quality or M8
acceptance evidence without a separate lighting, material-coverage, and camera
composition pass; they do not invalidate this import/reuse performance proof.
The ignored local report is written to
`artifacts/performance/blender-openusd-m8-representative/blender-openusd-benchmark.json`.

## Documentation Impact

This task document owns the experiment. The M8 tracker and simulation
architecture remain accurate because Genesis retains acceptance authority and
the proof introduces no production integration boundary.

## Open Decisions And Escalation Points

Promotion to an application renderer or DQA source would require a separate
architecture and milestone decision covering calibrated robot-mounted cameras,
temporal alignment, complete channel semantics, Genesis-state replay, and
renderer parity. The proof must not infer that decision from performance alone.

## Completion Checklist

- [x] Observable benchmark command and renderer worker are implemented.
- [x] Success and meaningful failure paths have focused coverage.
- [x] Focused tests and `just check` pass on the feature branch.
- [x] Smoke and representative artifacts are generated and visually inspected.
- [x] Canonical M8 and DQA acceptance contracts remain unchanged.
- [x] No application integration or unrelated Genesis work is included.
