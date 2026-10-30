# 0017: Incremental Composed-Stage Inventory Instead Of Shared-Base Reuse

Status: Accepted Date: 2026-07-25 Owner: Maksym Riabov Related requirements:
`ENV-009`, `ENV-010`, `ENV-012` Related architecture:
[Simulation architecture](../software/simulation/architecture.md) Related
decisions: [0004 Aggregate composition](0004-aggregate-scene-composition.md),
[0016 Blender offline rendering authority](0016-blender-offline-rendering-authority.md)

## Context

The offline renderer authors an OpenUSD presentation package per scene
(`export_o9_neighbourhood_stage` then `compose_offline_render_package`) and then
prepares a content-addressed `.blend`. A prior fix made the `.blend` prepare
cache hit across scenes, but ~15 s/scene of USD authoring (~11 s O9 export + ~4
s compose) still ran every scene. The original goal was to reuse a prepared
"base scene" across procedurally generated variants using USD composition
(sublayers/references/variants), so each scene would author only a small delta.

Investigation before implementation falsified the premise:

- **Scenes are independent per-seed samples, not variants of a shared heavy
  base.** `sample_residential_topology(seed, …)`, `_terrain_case(seed)`,
  `_terrain_profile(seed, …)`, and
  `_place_graded_frontage_on_terrain_grid(…, seed, …)` make terrain, topology,
  and house form seed-dependent. Even the O9 street context is only "mostly
  fixed": `_select_variant(profile_id, seed)` can pick a different
  `StreetContextVariant` per seed, `canonical_offset = seed % 5` perturbs
  context houses, and street furniture jitters trees/parked vehicles via
  `Random(seed)`. A geometry-keyed base layer therefore would not cache-hit
  across distinct seeds; the only seed-invariant content is the material library
  and sky, which are already cheap to author.
- **Per-frame reuse already exists.** For video (many frames per scene), the
  worker opens one `.blend` and applies per-frame transform deltas
  (`RenderFrameState.semantic_transforms`) without re-authoring; USD composition
  does not touch that axis because motion lives below the USD boundary.
- **The development inner loop is the real target.** Re-rendering one scene
  while iterating must be seconds, not minutes, and that authoring is genuinely
  per-seed, so the win must come from making authoring itself faster, not from
  cross-scene caching.

Profiling one scene (seed 811, `dublin-street-close`, 2134 objects, 193×193
terrain) showed the "simple operations" are not the cost. Authoring 2134 objects
≈ 2.7 s, dominated by:

- `_stage_inventory_digest` reading **every vertex back out** of USD and
  rounding ~167 k floats in Python, recomputed **once per composition layer**
  over the entire accumulated stage (O7, O8, O9 each re-hash everything below
  them);
- `validate_fixture_stage` re-traversing the whole growing stage at every layer,
  and additionally re-validating the base stage at the start of every append;
  and
- `validate_fixture_stage` internally recomputing the full stage-inventory
  digest a second time (its staleness check), duplicating the readback just
  performed.

The terrain points/faces Python loop the reuse idea assumed was hot is only
~42 ms — a red herring.

`stage_inventory_digest` is a persisted **parity contract** consumed across the
qualification corpus, controller sensor capture, previews, bindings, and
evidence (Decision 0004). Its value must not change. It hashes
*resolved geometry* (composed world matrix + points), explicitly "not serialized
USDA formatting", so the value can be produced more cheaply as long as the same
records in the same order are hashed.

## Decision Drivers

- Make per-scene USD authoring faster for every scene, including first render,
  not only for repeated/cached scenes.
- Preserve the exact persisted `stage_inventory_digest` value and the
  fail-closed validation guarantee (Decision 0004 parity contract).
- Keep the change reversible and contained; do not fork scene-generation
  semantics or add a cache that cannot hit.

## Considered Options

### Shared base layer + per-scene delta (original 0017 proposal)

Author invariant content once into a content-addressed base layer and compose a
thin per-scene delta. Rejected: terrain, topology, and context geometry are
seed-dependent, so the base would not be shared across distinct seeds; the only
invariant content is cheap; and per-frame motion is below the USD boundary. It
optimises an axis that does not carry the cost.

### Whole-stage memoization by scene digest

Skip authoring when a byte-identical scene already exists. Helps only exactly
repeated scenes (dev re-runs), which the `.blend` cache already partly covers,
and does nothing for the first render of each distinct scene.

### Incremental composed-stage inventory and validation (selected)

Read each authored prim back from USD exactly once. Carry an ordered
resolved-prim inventory forward across composition layers so each layer hashes
and validates only its newly authored prims, producing the identical final
digest a full readback would. Remove the redundant per-append base
re-validation, and let validation reuse the inventory instead of recomputing the
digest by a second full readback.

## Decision

Adopt the incremental composed-stage inventory. `stage.py` gains a
`StageInventory` accumulator: `_stage_inventory_digest`,
`validate_fixture_stage`, `export_geometry_stage`, and
`append_geometry_to_stage` accept an optional inventory that is extended in
place and reused by both the digest and the staleness check; `_write_sidecar`
(O8 path) does the same. Standalone callers pass nothing and keep the exact
full-readback behaviour, so a stage loaded from disk is still fully re-read and
tampering is still rejected.

`stage.Traverse()` is append-stable (verified), so reading each new layer's
prims in order and appending to the carried inventory yields byte-for-byte the
same ordered record list — and therefore the same `stage_inventory_digest` —
that a full readback of the final stage produces. The redundant base
re-validation at the start of each append is removed because the base was
already validated when its sidecar was produced and is not mutated before the
append; the composed result is still validated.

This is presentation-side and one-way; it changes only how the delivery stage's
digest/validation are computed, never scene or Genesis truth.

## Consequences

### Positive

- On a 3-layer, 2134-object build the authoring dropped from
  **4.39 s to 2.41 s (~45%)** with a **byte-identical**
  `stage_inventory_digest`, because each prim is read back once instead of once
  per layer plus twice per validation.
- Speeds up every scene's first render, not only cached re-renders.
- No change to the persisted parity contract, the sidecar schema, or any public
  signature (the inventory parameter is optional and defaults to prior
  behaviour).

### Negative Or Cost

- Correctness depends on `stage.Traverse()` remaining append-stable across USD
  versions; a regression test locks the incremental-vs-full-readback
  equivalence.
- Cross-layer carry is currently wired within `export_geometry_stage` /
  `append_geometry_to_stage` / `_write_sidecar`; threading one shared inventory
  through the full O1→O9 exporter recursion (so O9 never re-reads O7/O8 prims)
  is deferred because it would change return types across the Genesis-shared
  exporters. Each layer already reads its own stage once rather than twice.

### Follow-Up Work

- Optionally thread one `StageInventory` through the O7→O8→O9 offline chain to
  remove the remaining per-layer re-read of earlier layers.
- Revisit shared-base reuse only if scene generation is ever made profile-fixed
  (terrain/topology invariant per profile), which would be its own decision.

## Validation And Revisit Trigger

Validated by: (1) `test_incremental_inventory_digest_matches_full_readback` —
the carried-inventory digest equals the full-readback digest across a
multi-layer append; (2)
`test_validate_fixture_stage_still_fails_closed_without_inventory` — a tampered
stage-inventory digest is still rejected on a disk-loaded stage; and (3) the
existing O1–O9 stage-export and imported-assets parity suites pass unchanged
(identical digests). Revisit if a USD upgrade breaks traverse append-stability,
or if profiling on the real asset path shows the deferred cross-layer carry is
worth its blast radius.
