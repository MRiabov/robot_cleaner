# M8 P2 OpenUSD And Genesis Parity Evidence

Status: accepted P2 evidence. A fresh independent reviewer accepted P2 on
2026-07-14 at merged commit `7e8e1050b11097e1456694ac125184fbdd0a4b61`.
This evidence does not accept P3 or P4.

## Scope

P2 is the one-way delivery boundary from the validated neutral P1 fixture into
a generated OpenUSD stage and then into actual Genesis entities. It does not
make OpenUSD the source of procedural, terrain, robot, policy, or task truth.
The native P1 terrain remains a `gs.morphs.Terrain`, is digest-bound separately,
and is never replaced by a dummy USD prim.

`usd-core==25.11` is an explicit `render` extra dependency; the legacy
`genesis-world==1.2.2` backend is a separate `sim` extra and no longer supplies
the USD binding. `pxr` imports are statically confined to `simulation/openusd/`
and the Genesis OpenUSD adapter. The Genesis parity
harness receives resolved USD bounds through that boundary rather than importing
`pxr` itself.

## Reproduction

Run from the implementation worktree:

```bash
just check-m8-p2-usd-parity /tmp/m8-p2-parity-20260714
```

The command writes two independent `cold/` and `warm/` generated stages,
sidecars, Genesis camera rasters, native-box camera rasters, and one
`p2-fixture-parity.json` report. Generated files remain outside the repository.
The report fails closed if either export changes its canonical stage or sidecar
inventory, an entity/bounds/runtime-role binding drifts, a visual-only entity
has contact state, native-box contact/reset parity changes, or a checked-in
time/P2-pass-memory-growth/size/count budget is exceeded. The memory metric is
sampled resident-set growth relative to the start of each P2 pass; it does not
reuse a test worker's lifetime high-water mark from unrelated earlier scenes.

The implementation evidence used this digest-bound content:

| Item | SHA-256 |
| --- | --- |
| P1 fixture geometry including native terrain | `b433f57fe5d63d7048938da2c6246914bbc0541aaf622d5230a1604068553db5` |
| Native terrain input | `5aee659079c024b4f0817bf96236cbab7a7b1dfa2525168e964fdaa17ee5851d` |
| Generated stage inventory | `5c059634f872632afdc19ebcd1ae13c04260b653276e74ab18a62df09447e0b6` |
| Sidecar inventory, v2 runtime-locator contract | `4f6d5c1d3e4f94e08de807351c467837eb5278755481861770fa34737bd7cfff` |

The sidecar now names each actual Genesis entity as
`genesis.entity:<semantic-id>`, and records whether the geometry is a cube or
mesh, visible, and collidable. The five P1 geometry roots have one geometry
child each. Native terrain has no exported root and is represented explicitly
as native Genesis input instead.

## Observed development result

The command’s cold run measured 0.30 ms neutral compilation, 20.83 ms USD
export, 2.69 ms stage open/validated-bounds read, 7.74 s Genesis assembly, 4.25
s build, 2.10 ms reset, 0.83 ms step, and 196.20 ms camera render. Its peak
P2-pass RSS growth was 0.92 GiB. The warm run measured 0.24 ms, 6.62 ms, 2.53
ms, 31.04 ms, 1.03 s, 2.05 ms, 0.85 ms, and 178.74 ms respectively, with 0.24
GiB peak P2-pass RSS growth. Both runs produced 2,902-byte stages, 3,076-byte
sidecars, five exported roots, six Genesis entities including terrain, two USD
meshes, zero USD materials, and six rendered entities.

Every neutral/USD/Genesis AABB error was at most `1.985e-7 m`, under the
`1e-6 m` acceptance tolerance. The native `UsdGeom.Cube` parent and an
independently built `gs.morphs.Box` have identical observed AABBs, one parent
contact after a step (the matching dynamic child), stable reset AABBs, and
separately measured build/step/render paths. The visual-only pitched member is
rendered but has collision disabled and zero contact state after a step.

The same command additionally loads `p0_robot.urdf` as the native Genesis
robot at `(4, -4, 0.2)` in the stage/terrain scene. Its observed AABB remains
inside the native terrain XY bounds, while the five sidecar geometry entities
remain present. The original-detail `p2-native-terrain-robot.png` raster shows
the actual robot, terrain, and exported fixture together; this is the required
mixed native/USD integration proof, not a separately rendered robot image.

## Original-detail visual inspection

The P2 stage and native-box images were opened at original 640 x 480 detail.
They are actual Genesis camera outputs: the stage image shows the terrain and
five fixture forms; the native control image shows the same terrain, parent
box, and dynamic child. They are neutral diagnostic renders, so they do not
claim material, UV, glass, lighting, or LOD acceptance.

The explicit-sidecar revision invalidated the prior P1 sidecar-bound review
digest. The full P1 reissue was therefore generated at
`/tmp/m8-p1-reissued-after-p2-20260714`: 48 camera rasters across eight views
and six passes plus the direct P1 Genesis fixture. Every image was reopened at
original 960 x 720 detail. The shaded, edge, normal, semantic-ID,
world-bounds, and collision passes show the same real runtime terrain, nested
forms, pitched member, gable, and imported mesh; no blank, diagram, floating,
or changed-geometry defect was observed. The P1 portfolio records the new
sidecar digest and the `P1-TRACE-003` resolution.

## Failure coverage

Tests reject stable named failures for missing/extra prims, path collisions,
stale stage or sidecar inventory, unsupported geometry forms, native terrain
duplication, stale/ambiguous runtime locators, entity-name mismatch, invisible
emitted geometry, role/collision mismatch, and geometry-form mismatch. The
P2 parity command additionally fails for missing runtime entities, neutral/USD
or neutral/Genesis AABB drift, visual-only contact state, native-box contact or
reset drift, nondeterministic exports/bindings, and performance/count-budget
excess.

This evidence does not accept P3’s richer review capability or P4’s asset and
material pipeline. It also does not claim URDF robot integration beyond P2’s
native-content duplication rejection; later scene batches must exercise the
robot in their own integrated evidence.

## Independent acceptance result

An independent reviewer reproduced the parity command from a clean detached
checkout of the merged P2 commit, together with focused OpenUSD/Genesis tests
(17 passed) and `just check`. The cold and warm exports had the canonical stage
digest `5c059634f872632afdc19ebcd1ae13c04260b653276e74ab18a62df09447e0b6`
and sidecar digest
`4f6d5c1d3e4f94e08de807351c467837eb5278755481861770fa34737bd7cfff`.
The review confirmed the `1e-6 m` AABB tolerance, visual-only zero-contact
state, native Cube/Box contact and reset parity, and native terrain/actual
URDF robot integration without a duplicate terrain or robot. Its cold/warm
P2-pass RSS-growth measurements were 980,578,304 and 261,877,760 bytes,
respectively, within the unchanged 3 GiB budget.

The reviewer opened the P2 stage, native-box, and terrain-plus-URDF Genesis
rasters at original 640 x 480 detail and found real runtime mesh geometry with
no blank, floating, schematic, or duplicated-object defect. Because the P2
sidecar digest invalidated earlier P1-bound review evidence, they also opened
and rehashed all 48 reissued P1 960 x 720 rasters and the direct fixture; all
digests matched the manifests. The acceptance is confined to P2's delivery
boundary and does not approve P3 or later object/material work.
