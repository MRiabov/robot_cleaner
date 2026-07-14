# M8 P4 runtime-asset preparation evidence

Status: accepted on 2026-07-14 after merged implementation PR #90 and a fresh
independent original-detail review. The M8 tracker records acceptance against
the exact merged revision and independently reproduced evidence.

## Scope and boundary

P4 establishes the small, shared imported-asset path that later residential
object batches use. A local, license-safe source GLB is deliberately written
under ignored `data/m8-runtime-assets/`, so it is easy to locate and remove and
is never committed. The checked-in code contains no downloaded mesh, texture,
weight, or generated runtime output.

The path is:

```text
source GLB -> deterministic normalisation/decimation + texture preparation
           -> hash-bound runtime GLB + referenced USD layer
           -> composed USD instance and Genesis runtime-mesh adapter
```

The USD layer is derived from the prepared GLB's geometry, UVs, material slot,
bounds and hashes. Composition records the selected variant, LOD, material,
interaction role and collision decision on the instance. The OpenUSD boundary
validates the composed reference; Genesis validates the prepared hash and
triangle count, then loads only the exact prepared runtime GLB. It never
receives the high-detail source path or imports OpenUSD bindings.

Genesis' headless native USD loader currently produces a blank runtime entity
for a mesh reached through a referenced USD `Xform`. The OpenUSD boundary
therefore validates the generated reference and its mesh facts first, then the
Genesis adapter supplies the same hash-bound runtime GLB. This is not a copied
or separately modelled mesh and must remain explicit until the native loader
supports that reference form.

## Reproduction

From the feature worktree, the following commands generated the evidence:

```bash
just create-m8-runtime-asset-fixture data/m8-runtime-assets/fixture-source.glb
just prepare-m8-runtime-asset data/m8-runtime-assets/fixture-source.glb fixture.textured-lod 12 project://m8/fixtures/textured-lod fixture-v5 /tmp/m8-p4-runtime-assets-v5/prepared
just render-m8-runtime-asset /tmp/m8-p4-runtime-assets-v5/prepared/fixture.textured-lod.prepared.json /tmp/m8-p4-runtime-assets-v5/render
```

The source had 192 triangles. Its prepared runtime GLB has 12 triangles,
8 vertices, metres/Z-up orientation, a single material slot and UVs. The
runtime GLB digest is
`72b1dc3de61e24438bfa44387335b973002c80680ed3765bc9ea2b832b2c1ef2`;
the referenced USD-layer digest is
`6f7df4425402b02dc68871fee1f15b531856d3ca334406bac9ee8f77be5ab6a8`.

The direct-GLB and validated-USD-reference Genesis rasters are byte-identical:
`f4712652ace192be975c6dcb749bb8f1f0fb1fded4acd1099c8ba77092aee723`.
This demonstrates that both runtime routes bind the same prepared geometry;
it does not claim that native Genesis USD reference rendering works.

## Actual Genesis review portfolio

`runtime-asset-review-manifest.json` has digest
`fe79f08cc8fc76ca530c45358a4324af4fe8f39e86993c579e761e881d8d53f9`.
It binds the two asset digests above to all 18 original 960 x 720 raster
artifacts. Each uses an actual Genesis camera and the exact runtime GLB:

| View | Passes | Visual purpose |
| --- | --- | --- |
| Front | shaded, semantic ID, collision, normal, edge, world bounds | texture/UV continuity and front silhouette |
| Side | shaded, semantic ID, collision, normal, edge, world bounds | side topology, support contact and collision coverage |
| Perspective north-east | shaded, semantic ID, collision, normal, edge, world bounds | combined volume, material, edge and collision fit |

The red semantic and yellow collision colours are labelled diagnostic overlays,
not proposed real-world materials. The shaded pass is the only material-review
view; it retains the source's red/blue checker texture. The collision pass is
the identical runtime mesh because this fixture selects `runtime_mesh`, not an
unmeasured proxy. Edge is calculated from Genesis' actual normal pass, and the
bounds overlay includes the hash-bound mesh's metres-space AABB.

Implementation inspection opened every raster at original detail. Observed:
the textured 12-triangle box is grounded, intact and visible from all three
views; its checker texture remains present on the front/perspective face;
the normal and edge passes show a closed six-faced volume without detached
shards; the yellow collision mesh coincides with the shaded silhouette. No
floating, duplicate, blank, or collision-fit defect was found. These are
implementation observations only; the manifest intentionally says
`PENDING_VISUAL_INSPECTION` for independent acceptance.

## Defects discovered and resolved during implementation

1. The original fixture called `unmerge_vertices()` before quadric decimation.
   At a 12-triangle LOD this disconnected every triangle and yielded a scattered
   shard cloud. The fixture now preserves a connected topology before QEM;
   the actual Genesis portfolio above verifies the repaired low LOD.
2. A native Genesis USD-reference attempt produced blank geometry. The explicit
   validated-reference/runtime-GLB adapter described above replaces that
   unsupported render route without weakening USD reference validation.

## Automated checks

The named general and Genesis tests cover deterministic output, provenance,
units/orientation, licenses, hashes, UV/material requirements, collision-role
selection, triangle budgets, derived USD facts, variant/LOD/material instance
metadata, direct runtime rendering, and the hash-bound 18-raster portfolio.

Before review, run:

```bash
uv run --locked pytest tests/general/test_runtime_assets.py tests/general/test_cli_runtime_assets.py -q
uv run --locked pytest tests/genesis/test_runtime_assets.py -q
just check
```

## Independent acceptance

The independent reviewer used a clean detached checkout of merged revision
`699a228221f0df29ddc6c3dafb963c8c261d993b`. They reproduced the local asset
preparation/render commands, passed `just check`, the named 6-test preparation
and CLI suite, and the named 3-test Genesis suite. They also confirmed the
exact-merge GitHub checks: Python quality (244 tests), Genesis CPU integration
(26 tests), Genesis rendering, and GitGuardian all passed.

They rehashed all 18 listed review artifacts and opened those individual
960×720 images plus the two 800×600 direct/reference images at original detail.
Their observations match the implementation record: grounded intact low-LOD
geometry, visible continuous checker UV texture, matching collision silhouette,
closed normal/edge forms, matching bounds, and no blank, floating, duplicated,
or detached-shard geometry. The native referenced-Xform limitation remains
documented and is not represented as native USD render success.
