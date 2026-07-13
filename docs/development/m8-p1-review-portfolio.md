# M8 P1 Real-Genesis Review Portfolio

Status: implementation review evidence only. `P1` remains **Not accepted**
until this merged portfolio receives a fresh independent acceptance review.

## Purpose and scope

The first P1 repair made the small fixture materialize in Genesis and checked
its entity names and runtime AABBs. Its independent review correctly found that
one raster was not sufficient visual evidence under the M8 tracker. This
portfolio closes that evidence gap without changing the P1 geometry contracts.

It renders the exact geometries returned by `p1_fixture_geometry()` through the
existing generated-stage/runtime mapping. The review manifest records both the
P1 geometry digest and the stage/sidecar digests, so the camera images can be
bound to the compiled geometry rather than to a separately authored diagram.
Using the existing runtime-review path here does **not** accept P2 or P3: P1
uses it only as a camera delivery mechanism for its required fixture review.

## Reproduction

Run from the implementation worktree:

```bash
just render-m8-runtime-review p1-fixture /tmp/m8-p1-review-portfolio-20260713
```

The command writes 48 PNGs and
`runtime-review-manifest.json`. The PNGs are camera rasters of Genesis runtime
entities, not drawings, SVGs, or bounds projections. Generated evidence stays
outside the repository; the manifest records SHA-256 digests for every image.

The reviewed output used these binding digests:

| Item | SHA-256 |
| --- | --- |
| P1 fixture geometry | `59a3796544cc18e25667098661326250eeb55c593afbbfc0fd9551ad69ed96ec` |
| Generated stage inventory | `5c059634f872632afdc19ebcd1ae13c04260b653276e74ab18a62df09447e0b6` |
| Runtime sidecar inventory | `07386c36004ce338e6d2967ca4bccde19e64b4828f74c373c7914b4cb3eb8956` |

Any change to the P1 geometry digest or the review revision invalidates this
review and requires a fresh portfolio. `m8-runtime-review-v2` supersedes the
earlier incomplete portfolio.

## Required review set

Each of the following views was opened at its original 960 x 720 detail:

- front, rear, left, right, top, bottom;
- perspective-north-east and perspective-south-west; and
- shaded, edge, normal, semantic-ID, world-bounds, and collision passes.

Every pass includes a one-metre reference bar. The semantic pass adds an
in-image mapping from runtime colour to semantic ID. The world-bounds pass is
the shaded Genesis raster with compiled P1 world AABBs overlaid; it is not a
reconstructed geometry image. The collision pass colours the active runtime
collision role over the same visible runtime mesh. Anchors, support/contact
regions, and cleanable panes are `NOT_APPLICABLE`: this geometry-only fixture
contains none of those concepts.

## Original-detail observations

| Pass | Concrete observation |
| --- | --- |
| Shaded | All eight cameras show the terrain patch, nested parent/child form, pitched member, extruded gable, and imported mesh. The top and bottom views reveal their relative footprint/underside placement; the opposing three-quarter views reveal depth that the orthographic views hide. |
| Edge | The camera-derived edge images expose the exterior outline of each fixture form, including the gable profile, pitched member, imported-mesh boundary, and nested child against its parent. No camera output was blank or substituted with a bounds drawing. |
| Normal | The face-normal colours change at the expected planar faces in every view. The magenta/green/blue colours are normal-vector diagnostics, not residential materials or semantic classes. |
| Semantic-ID | The five materialized P1 semantic IDs are visibly separated and the legend identifies each colour: extruded gable, imported mesh, nested child, nested parent, and pitched member. |
| World bounds | Every camera contains the compiled AABB table in metres alongside the shaded Genesis raster. The listed values visibly correspond to the rendered relative positions and preserve the scale reference. |
| Collision | Runtime collision-role colours are rendered on the same meshes. The distinct blue pitched member and red nested child make the role overlay separable from the semantic-ID overlay. |

## Defects and resolutions

| ID | Finding | Resolution |
| --- | --- | --- |
| `P1-VIS-001` | The previous evidence had one camera raster and lacked the required canonical views and diagnostic overlays. | `m8-runtime-review-v2` emits and digest-records all eight views and six required passes, including scale, semantic/member legend, bounds, and collision overlays. |
| `P1-VIS-002` | A neutral geometry fixture cannot evidence material/UV, glass, lighting, LOD, cleanable panes, or support/anchor behaviour. | These are explicitly excluded from P1 rather than marked as passing. The existing manifest records factual `NOT_APPLICABLE` values; later object batches must render and review the applicable properties. |

Genesis may log a non-watertight inertial-estimation warning while it builds the
native terrain collider. The terrain-only reproduction described in
[`m8-p1-remediation.md`](./m8-p1-remediation.md) shows that it is a native
terrain-collider diagnostic, not a raster or fixture-OBJ defect. It did not
prevent any of the 48 reviewed camera outputs from being generated.

This document is deliberately not an acceptance verdict. The next independent
reviewer must validate the merged command, manifest, and original-detail images
before the P1 status in the delivery tracker changes.
