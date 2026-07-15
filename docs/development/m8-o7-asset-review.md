# M8 O7 Vegetation Asset Review Log

Status: implementation evidence only; O7 is not accepted.

## 2026-07-14 — Rejected authored foliage extraction

Source retained locally only:
`data/source-assets/opengameart-foliage-1/`.  The source was the supplied
`Trees.gltf` scene from the CC0 OpenGameArt Foliage_1 package.  The extracted
`Tree_1` assembly was converted only to flatten its supplied scene hierarchy,
normalise its ground datum, and prepare the standard hash-bound runtime GLB and
USD layer.  No tree geometry was authored by this repository.

Prepared candidate:

- asset ID: `oga.foliage-tree-1`;
- runtime GLB digest:
  `59e1ca02b55889e9d24277b5ce3b288b88c1c9918b278e09bd6c8599bb7a148f`;
- source and derived data: `data/` only, deliberately untracked.

Actual Genesis visual-only review was rendered at 960x720 from front, side and
north-east perspective, with shaded, semantic-ID, normal, edge and bounds
overlays.  The review used `KinematicEntity` deliberately and makes no
collision claim.

Defect: the prepared assembly appeared malformed in Genesis: its foliage and
trunk components did not retain a coherent upright tree silhouette after the
supplied glTF hierarchy was flattened.  The first fixed-camera attempt also
clipped the model because review poses assumed a small prop.

Resolution:

1. The reusable asset-review component now derives camera poses from prepared
   bounds (`fix(m8): frame asset reviews from mesh bounds`).
2. The candidate remains rejected and is not referenced by the O7 scene
   exporter or treated as visual/collision evidence.
3. A replacement must preserve an authored tree's hierarchy/material payload
   through the standard prepared GLB path, then receive a fresh full review.

This record invalidates neither the source archive nor existing O7 prototype
assets; it specifically prevents this extracted candidate from being promoted.

## 2026-07-14 — Rejected CC0 pine-tree-group Genesis import

Source retained locally only: `data/source-assets/happykeys-pine-trees/`.
The source is the authored `PinetreeGroup.glb` from Trekkerac's CC0 Low Poly
Pine Trees package at <https://happykeys.itch.io/pine-trees>.  It is a genuine
asset, not repository-authored geometry: source digest
`b71ae1fdb2419c9ad2ae5f0d07e054a8e58f463edde0f653b4b21069a532e98a`,
9,228 triangles, UVs, and a base-colour material.  The prepared candidate kept
that mesh within its 10,000-triangle budget and is stored only under ignored
`data/m8-runtime-assets/happykeys/pine-tree-group/`.

Actual Genesis Kinematic visual review was rendered at 960x720 and every
original-detail output was opened: front, side, and north-east perspective;
shaded, semantic-ID, normal, edge, bounds, and diagnostic collision colour.
The review manifest is
`/tmp/m8-o7-pine-tree-review/runtime-asset-review-manifest.json` and binds
runtime GLB digest
`9fe31b0f2876c8b2eb8dbb7db1a1605cfaf85b4b22e77d07492b341f4c99ee1b`.

Defect: all three shaded views are blank; normal, edge, semantic, and collision
passes likewise contain no rendered asset although the prepared/site AABB is
non-empty.  This is a renderer/import compatibility failure, not evidence that
the tree is present or suitable for the scene.

Resolution: do not reference this candidate from the O7 exporter.  The local
source is retained for reproducing the fault.  O7 still needs a different
authored tree source which is visibly renderable by the exact Genesis runtime
path before it can be accepted.

## 2026-07-14 — Rejected current Kenney oak prototype

The currently referenced `kenney.tree-oak` runtime asset was also rendered at
960x720 through the same real Genesis visual-only path.  Its shaded front and
north-east views were opened at original detail.  The 196-triangle mesh did
not read as a coherent upright tree: the visible teal canopy and brown trunk
appeared separated/sideways in the review framing.  It cannot pass O7's
recognisable tree, trunk, canopy, or root visual criteria.

Resolution: retain the asset preparation code only as a pipeline fixture.  It
is prototype inventory, not accepted O7 scene evidence.  The O7 catalogue must
move to a reviewed authored tree source before O7 can be proposed for review.
