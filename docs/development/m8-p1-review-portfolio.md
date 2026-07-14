# M8 P1 Real-Genesis Review Portfolio

Status: accepted P1 evidence. A fresh independent reviewer accepted P1 on
2026-07-14 after reproducing this merged portfolio at
`b2b235113d7d984e467ad5c3cf5bf65a194c6f7e`. This P1 evidence did not itself
accept P2 or P3; P2 was later accepted independently after its sidecar-v2
reissue and runtime-parity review. It does not accept P3.

## Purpose and scope

The first P1 repair made the small fixture materialize in Genesis and checked
its entity names and runtime AABBs. Its independent review correctly found that
one raster was not sufficient visual evidence under the M8 tracker. This
portfolio closes that evidence gap without changing the P1 geometry contracts.

It renders the exact geometries returned by `p1_fixture_geometry()` and the
central native-terrain input through the existing generated-stage/runtime
mapping. The review manifest records the fixture, native-terrain, stage, and
sidecar digests; each fixture input then names the Genesis entity that was
actually rendered and records its observed runtime AABB. Thus the camera images
are bound to compiled geometry rather than to a separately authored diagram.
Using the existing runtime-review path here does **not** accept P2 or P3: P1
uses it only as a camera delivery mechanism for its required fixture review.

## Reproduction

Run from the implementation worktree:

```bash
just render-m8-runtime-review p1-fixture /tmp/m8-p1-runtime-binding-20260714
```

The command writes 48 PNGs and
`runtime-review-manifest.json`. The PNGs are camera rasters of Genesis runtime
entities, not drawings, SVGs, or bounds projections. Generated evidence stays
outside the repository; the manifest records SHA-256 digests for every image.

The reviewed output used these binding digests:

| Item | SHA-256 |
| --- | --- |
| P1 fixture geometry, including native terrain input | `b433f57fe5d63d7048938da2c6246914bbc0541aaf622d5230a1604068553db5` |
| Native terrain input | `5aee659079c024b4f0817bf96236cbab7a7b1dfa2525168e964fdaa17ee5851d` |
| Generated stage inventory | `5c059634f872632afdc19ebcd1ae13c04260b653276e74ab18a62df09447e0b6` |
| Runtime sidecar inventory | `4f6d5c1d3e4f94e08de807351c467837eb5278755481861770fa34737bd7cfff` |

Any change to the P1 geometry, native-terrain, stage, sidecar, or review-revision
digest invalidates this review and requires a fresh portfolio.
`m8-runtime-review-v3` supersedes the incomplete v2 portfolio.

The v3 `runtime_mapping` contains all six P1 fixture inputs. Five entries carry
the USD geometry-prim path, actual Genesis entity name, observed AABB, and an
explicit compiled-versus-runtime AABB error at or below `1e-6 m`. The sixth
entry records the intentionally native `fixture.terrain` input digest, its
actual Genesis entity name, and observed AABB. Native terrain deliberately has
no dummy USD prim; its explicit native delivery kind makes that exception
inspectable rather than silent.

## Required review set

Each of the following views was opened at its original 960 x 720 detail:

- front, rear, left, right, top, bottom;
- perspective-north-east and perspective-south-west; and
- shaded, edge, normal, semantic-ID, world-bounds, and collision passes.

Every pass includes a one-metre reference bar. The semantic pass adds an
in-image mapping from runtime colour to semantic ID. The world-bounds pass is
the shaded Genesis raster with compiled P1 world AABBs overlaid; it is not a
reconstructed geometry image. The collision pass colours the active runtime
collision role over the same visible runtime mesh. The P1 review scene freezes
the fixture bodies while it renders, preventing the dynamic-role child from
resolving its initial contact and changing the compiled-pose evidence; collision
roles remain visible. This is geometry-review-only and does not claim P2
dynamic-role or contact parity. Anchors, support/contact regions, and cleanable
panes are `NOT_APPLICABLE`: this geometry-only fixture contains none of those
concepts.

## Original-detail observations

| Pass | Concrete observation |
| --- | --- |
| Shaded | All eight cameras show the terrain patch, nested parent/child form, pitched member, extruded gable, and imported mesh. The top and bottom views reveal their relative footprint/underside placement; the opposing three-quarter views reveal depth that the orthographic views hide. The direct P1 Genesis fixture was also reopened at original detail with the same v3 fixture digest. |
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
| `P1-TRACE-001` | The v2 review manifest mapped semantic IDs only to USD paths. It omitted observed Genesis entity names/AABBs and the native terrain from the digest-bound review chain. | v3 captures the Genesis entities created by the adapter, validates every exported-form AABB against its compiled bound, and records concrete entity/AABB observations for all five USD forms plus the explicit native-terrain input digest and entity. |
| `P1-TRACE-002` | The dynamic child resolves its initial fixture contact during a physics step, moving its runtime AABB by about 9.7 cm and making a compiled-pose review dishonest. | The P1 review instance now freezes bodies while preserving their collision-role diagnostic colours. The manifest declares this review-only mode; future P2 evidence must separately prove dynamic contact/reset parity. |
| `P1-TRACE-003` | P2 replaced the opaque `fixture.native-or-usd:*` sidecar locator with an explicit `genesis.entity:<semantic-id>` locator plus visibility, collision, and geometry-form fields. This legitimately changed the sidecar digest after P1 acceptance. | The full 48-raster portfolio and direct Genesis fixture were regenerated from the P2 sidecar v2 and reopened at original detail. The P1 geometry, terrain, stage inventory, entity names, and observed AABBs are unchanged; P2 records the new sidecar digest and its runtime parity proof. |

Genesis may log a non-watertight inertial-estimation warning while it builds the
native terrain collider. The terrain-only reproduction described in
[`m8-p1-remediation.md`](./m8-p1-remediation.md) shows that it is a native
terrain-collider diagnostic, not a raster or fixture-OBJ defect. It did not
prevent any of the 48 reviewed camera outputs from being generated.

## Independent acceptance result

On 2026-07-14, a fresh reviewer reproduced the 48-raster runtime portfolio and
the direct fixture render at original 960 x 720 detail. They recomputed every
portfolio PNG digest and the direct raster digest against their manifests;
all matched. Focused P1 tests passed (32 tests), as did `just check`. The
reviewer confirmed the five USD forms each bind a semantic ID, USD prim, actual
Genesis entity, and observed AABB within `1e-6 m`; the terrain is explicitly
native Genesis content with a matching input digest, actual entity, observed
AABB, and no dummy USD prim.

The review found no blocking visual defect. The P1 freeze mode remains limited
to compiled-pose geometry review, so it makes no claim about P2 dynamics,
contacts, reset, or performance parity. The delivery tracker records the
corresponding P1 acceptance.
