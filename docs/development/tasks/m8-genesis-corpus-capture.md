# Agent Task: Capture The ENV-012 Genesis Training Corpus

Status: Implemented; unaccepted and incomplete for M8 qualification
Owner: Maksym Riabov
Branch: `feature/m8-genesis-corpus-capture`
Base: `feature/m8-synthesis-corpus`

## Outcome

An exact prefix of the preregistered ENV-012 neutral corpus can be rendered by
the actual Genesis rasterizer into aligned RGB, metric depth, semantic-class,
and normal channels. Every requested unit produces either one immutable capture
record or one retained failure. The same report registers M8 render, spatial,
and terrain sources at the M9 data-supply boundary without claiming that M8 or
any downstream DQA gate is accepted.

## Source Requirements

- Product requirement: [`ENV-012`](./p0-procedural-environments.md)
- Implementation milestones: M8 ENV-012 and M9 DQA-9
- Owning architecture:
  [simulation architecture](../../software/simulation/architecture.md)
- Data consumers: M13 `DQA-13`, M14 `DQA-14`, and M16 `DQA-16`

## Dependencies

- PR #137 defines the executable DQA-10 through DQA-22 source requirements.
- PR #138 supplies the exact 1,000-entry neutral synthesis plan and corpus.
- This task must merge after both.

## In Scope

- Actual Genesis rasterizer capture of RGB, depth, entity segmentation, and
  normals from the exact neutral scene geometry.
- A calibrated fixed site-overview camera and explicit renderer revision.
- Stable semantic-class IDs derived from transient Genesis entity IDs.
- Class/material mesh grouping to reduce raster entities without changing
  vertices, faces, transforms, material classes, or the neutral instance truth.
- Exact success/failure accounting, artifact hashes, and source catalogs.
- CPU rendering of all four channels in one call, with one shared scene atlas
  per corpus batch.

## Out Of Scope

- Physics, collision, support, reset/spawn, robot motion, contact, or cleaning
  acceptance. `FAST_KINEMATIC_VISUAL` intentionally creates zero rigid entities.
- Instance masks. Raster semantics are scene-object kinds; the neutral manifest
  remains the source of exact instance identity and geometry.
- Policy-visible observations, robot-mounted sensor extrinsics, trajectories,
  action alignment, occlusion/missingness labels, degraded/unsafe examples, or
  evaluator outcomes.
- M8 object-family acceptance and the complete M8-FINAL Genesis run.

## Contracts And Invariants

- Inputs are an ordered exact prefix of one neutral corpus report and its
  manifests. Manifest and generator digests must match before Genesis starts.
- Output channels have identical height and width and are joined by one unit,
  camera, generator, renderer, and manifest identity.
- RGB is an observation artifact. Semantic and normal arrays are training-only
  truth; depth is retained as an observation artifact. No evaluator truth is
  emitted.
- Genesis compact segmentation IDs are never persisted as label identity. They
  are normalized to stable sorted scene-object-kind IDs; background is `-1`.
- A failed unit is not retried, replaced, filtered, or silently omitted.
- Raster pixels need not be byte-identical across fresh Genesis processes.
  Every run records exact artifact hashes; reproducibility means pinned inputs,
  revisions, camera, and processing with numeric/image tolerances.
- Genesis 1.2.2's all-camera batch renderer was evaluated and rejected for this
  batch because it requires a CUDA backend while the repository lifecycle owns
  a CPU Genesis backend. Enabling a GPU backend is a separate runtime decision,
  not a command-line switch on this generator.

## Acceptance Scenarios

### Scenario: aligned actual-Genesis capture

- Given one generated neutral scene and a fixed calibrated camera,
- When the capture runner builds its kinematic visual atlas and renders once,
- Then RGB, depth, semantic, and normal artifacts have matching resolution,
  every visible semantic value has a stable class label, and no rigid entity is
  present.

### Scenario: invalid or failed source

- Given a requested result with a missing, invalid, mismatched, or unrenderable
  manifest,
- When the corpus runner processes its batch,
- Then that exact unit receives one structured failure and the final report
  fails without substitution.

## Model And Data Work

- Business hypothesis and product-relevant outcome: exact generated visual and
  geometric pairs can supply perception/grounding training without leaking
  evaluator-only job outcomes.
- Exact responsibility materially owned by the model: none in this task.
- Actual deterministic policy baseline: not applicable; this is a source
  generator, not a policy.
- Oracle upper bound: exact neutral geometry and raster-derived training truth.
- Model and model provider, weights, and license: none.
- Dataset/generator/label/split/calibration revisions: ENV-012 synthesis split,
  residential grammar v2, renderer `m8-genesis-corpus-renderer-v1`, calibrated
  `site-overview` camera, class-level semantic labels.
- Owning gates: M13 DQA-13, M14 DQA-14, and M16 DQA-16. This implementation is
  `IMPLEMENTED_UNACCEPTED`; it does not supply development/validation splits,
  visibility/missingness, negative examples, or multi-view temporal strata, so
  those gates remain open and route to their named earliest owners.

## Required Verification

```bash
just check
PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis/environment/test_corpus_capture.py -q --timeout=180
just capture-m8-genesis-corpus 2 2 /tmp/robot-cleaner-m8-synthesis-1000-discriminated /tmp/robot-cleaner-m8-capture
```

## Demonstration Or Evaluation Artifacts

- `genesis-capture-report.json`
- `data-source-catalog.json`
- Per-unit `rgb.png`, `depth.npy`, `semantic.npy`, and `normal.npy`
- Measured two-scene CPU batch timing, peak RSS, entity counts, and inspected
  four-channel diagnostic strip recorded in the PR.

## Documentation Impact

This task documents an executable unaccepted source beneath ENV-012. It does
not alter M8 object acceptance, M3-R1 dependencies, or the P0 90% qualification
gate.

## Completion Checklist

- [x] Observable capture and catalog outcome is implemented.
- [x] Success and exact failure-accounting paths are tested.
- [x] `just check` passes on the final revision.
- [x] The demonstration is reproducible from pinned inputs.
- [x] Canonical claim boundaries remain explicit.
- [ ] PR validation and measured artifacts are recorded.
