# M8 Procedural Residential Environment Delivery Plan

Status: Recovery in progress; `P1`-`P4` remain accepted foundation plumbing;
no `O1`-`O9` 3D object batch is currently accepted against the complete
current-revision evidence contract; `M8-FINAL` remains unaccepted
Owner: Maksym Riabov
Scope owner: [M8 procedural residential environment task](./p0-procedural-environments.md)
Audited code revision: `71032fefd9ad26873cc392f875f5393e3fb4bcf7`
(2026-07-21 implementation audit)

## Outcome

M8 delivers a procedural generator that produces coherent residential work
sites as actual three-dimensional Genesis scenes. A person reviewing M8 must be
able to inspect houses, windows, front/side/rear gardens, terrain, imported
assets, and neighbourhood context as the robot and Genesis cameras see them.

The generator is not complete because it has schemas, a large test count, a
coverage table, or drawings of object bounds. It is complete only when the
runtime meshes are assembled into useful sites, rendered through the real 3D
path, validated geometrically and visually, and accompanied by executable task
truth.

[`M3-R1/R6`](./p0-genesis-robot-mobility.md) was accepted by the product owner
on 2026-07-17. M8 motion-dependent spawn, route, retreat and task evidence may
now use that accepted complete robot, its wheel/articulation controllers, its
bounded compliant-brush mode and its M5/M7 Genesis reruns. Scene or task truth
still does not become executable robot-motion or cleaning-contact evidence
merely because its geometry is valid; every O5+ scene must run the required
robot support, stability, contact, boundary, clearance, route and retreat
checks against the accepted robot revision.

## Current Implementation Audit — 2026-07-21

This audit separates implementation maturity from acceptance. A capability may
be merged and covered by deterministic tests while its current Genesis evidence,
motion-backed proof, performance measurement or independent review remains
open. Historical product-owner verdicts are retained below as provenance, but
they do not make an object batch currently accepted after later integrated
scene, material, asset, terrain and runtime changes.

The audit inspected merged code, tests, checked-in catalogs and local retained
evidence at `71032fefd9ad26873cc392f875f5393e3fb4bcf7`. A focused set of 119
simulator-neutral O3-O7, O9, corpus-analysis and qualification-orchestration
tests passed. That verification establishes deterministic contract behavior; it
does not replace Genesis execution or independent visual review.

| Area | Verified merged implementation | Remaining work before acceptance |
| --- | --- | --- |
| `O1`-`O2` | Terrain/street base and structural-house implementations retain their historical reviewed slices. | Regenerate and independently review current-revision integrated evidence; do not inherit the 2026-07-17 verdict across subsequent scene/material/runtime changes. |
| `O3` | Doors/base windows, weighted subdivisions, exact pane truth, clean/light/moderate/heavy/adhered soiling, policy/evaluator separation, textured Genesis comparison views and progressive-removal views are implemented and tested. | Run and independently inspect the complete current-revision Genesis portfolio and bind the verdict to its exact digests. |
| `O4` | Shaped/projected/multi-plane glazing, canted/bow/conservatory forms, operable sections, exact pane boundaries, member-aware cleaning paths and unsupported-form rejection are implemented and tested. | Regenerate the complete shape/subdivision/projection/cleaning-head review matrix and obtain one batch-level independent verdict. |
| `O5` | Front-garden/access assemblies, complete reset-state spawn contracts, deterministic default selection, two-approach geometric routing and safe-return truth are implemented and tested. | Execute current-revision robot motion through the route and retreat, not only reset/settle or geometric preflight, then independently review the integrated portfolio. |
| `O6` | Side/rear access, backyard object families, water exclusions, ownership/support validation and narrow/blocked/recovery truth are implemented and tested. | Prove route/retreat and relevant object-clearance outcomes with the represented robot in Genesis and independently review the current portfolio. |
| `O7` | Grounded tree-member semantics, root-driven route effects, imported foliage and reachable-versus-distant interaction roles are implemented and tested. | Prove current Genesis collision/protected-object behavior for reachable vegetation and independently review the isolated and integrated portfolios. |
| `O8` | Generic acquisition/preparation/catalog/stage paths, role-aware placement, budgets, development distribution lock and all 13 acceptance-selected imported CC0 source families exist. Van and wheelie-bin are optional development fixtures. | Publish/use the accepted 13-family `M8_REVIEW` selection, inspect exact runtime assets and prove movable-object dynamics. |
| `BG-1` | Level-aware visual-only interior dressing is merged. | Produce controlled current Genesis evidence and independent review. |
| `O9` | Bounded seeded neighbourhoods, source-profile axes, full-bounds interaction-envelope classification and enforced `KinematicEntity` loading are implemented and tested. Replayable movable-object, vehicle and grounded windfall-branch translations author only geometrically solvable replans and bind stale-route rejection to measured runtime AABBs. Fresh-process tiered/all-rigid benchmark modes and a fail-closed parity/cost comparator are implemented. | Obtain current-revision Genesis mutation and tier-comparison evidence; add assembly-correct gate/door events; complete realistic accepted asset/LOD review; and independently close the street checklists. |
| `ENV-012` / `M8-FINAL` | Exact-denominator execution, coverage analysis, review selection/closure, population reservation and fail-closed evaluation machinery are implemented. | Materialize and inspect the accepted `M8_REVIEW` selection, execute the full 1,000-scene run twice as required, close the 100-scene review sample, publish sealed disjoint populations and pass the final evaluator. |

Two cross-cutting implementation gaps are not owned adequately by the old
object checklists:

1. The full corpus executor now rejects the former one-step placeholder and
   invokes the safety-authorized wheel controller for every authored O5/O6
   route. Its evidence contract requires measured waypoint arrival, all four
   wheel contacts, no unintended chassis contact, required approach visits and
   return to the safe completion pose; authored blocked routes remain explicit
   non-motion outcomes. Measured mobility-hold drift pauses the workflow and
   enters a bounded controlled-recovery transition; the parked assemblies must
   converge to the canonical hold before mobility can resume. The first physical
   prefix exposed that the v5 route planner reserved half-width clearance while
   the controller turns in place; v6 reserved the qualified chassis reset
   envelope. A later physical prefix reached a non-drivable high-grade entrance
   transition that the scene already declared as requiring steps. Access v8 now
   consumes that vertical-access truth and records `GRADE_BLOCKED` rather than
   overclaiming a clear 2D centerline. Scenes with no executable route remain
   honest blocked outcomes. Current access-v8 unit 44 (`seed=100044`) physically
   completed all 14 waypoints, both required approaches and safe retreat with all
   four wheels supported, no chassis contact, `0.0431 m` maximum arrival error and
   zero recovery attempts. Its corpus unit remains failed because the obsolete
   one-step `maximum_step_s=5` budget rejects the measured `107.86 s` route cost;
   multiple route types must be benchmarked before replacing that contract.
   Independent O5/O6 review must also pass. Movable clutter/bicycle, protected
   customer-vehicle and grounded windfall-branch events now have explicit
   translation families, simulation-time triggers, exact invalidated routes,
   measured-AABB replans and stale-route rejection evidence. Dynamic-site v3
   also retains every unchanged collider projection that the accepted baseline
   route already clears, preventing a new detour from crossing unrelated scene
   geometry. The exact 1,000 neutral plan authors 147 movable-object, 20 vehicle
   and 101 vegetation events without retry or replacement. Two complete v14
   neutral materializations are byte-identical across all scene files and report
   digest
   `7af951cbfdb437d29a9857796a615a0ce16502a1d5a06ea97ccb63a4b9e0021e`;
   both retain 1,000 valid manifests, 1,000 unique structural signatures and no
   coverage failures under `dynamic-neutral-v14-safe-1000-r1` and `-r2`.
   A motion replay then exposed that the corpus executor rendered the complete
   O1--O9 stage but loaded the legacy O6 development bundle for physics, so an
   accepted imported bicycle had no runtime entity under its neutral event ID.
   Runtime mapping revision `m8-final-o1-o9-runtime-v3` now builds the same
   integrated stage and `M8_REVIEW` catalog used by qualification rendering,
   includes O6 rear-ground terrain aliases, and binds imported `asset.*`
   replacements back to the neutral semantic IDs used by task truth. It rejects
   alias collisions before reset and records the integrated sidecar/mapping in
   qualification evidence. O8 stage revision `m8-o8-imported-assets-v5` also
   preserves each neutral proxy's authored rotation; the former exporter
   silently dropped the bicycle's 90-degree yaw, swapping its measured runtime
   footprint and invalidating an otherwise solvable replan. Route-execution v2
   scales its bounded control horizon with the longest authorized segment plus
   a fixed turning allowance instead of imposing a hidden roughly 6 m ceiling.
   Local dispatch record `20260722T022215Z-2fecc8e2` then loaded 831 mapped
   semantics with matching render/runtime sidecar digest
   `0bc358c263044a455ebb7b6d334d933b8d9c574d4b026f1640bbc5fd8708a09b`
   and stage digest
   `b48951cb0bdeaa15ac5e1562624702015848a50eda6a8fd0f957dc5e166bae50`.
   It completed the front route, accepted the measured-AABB dynamic replan and
   passed the old long-leg timeout, then correctly paused on real chassis
   contact at the rear-garden segment. That fail-closed result routes to the O6
   access/collider source; safety was not weakened. The rendered lot-entry view
   was also materially occluded by the frontage fence and is not acceptable
   visual-review evidence. The same investigation found an earlier-source
   blocker: frozen unit 226's neutral reset pose cannot satisfy support on the
   authoritative materialized Genesis height field. Materialization now
   preserves the frozen X/Y/yaw and rejects that mismatch instead of silently
   resampling a different route. The earliest neutral-terrain admission source
   must be repaired and a new preregistered corpus produced before the two full
   Genesis executions can begin. Current-revision Genesis execution is still
   required, and assembly-correct hinged gate/door changes remain open.
2. The scope-owning M8 task requires a bounded Genesis rigid-terrain versus
   supported MPM/FEM/PBD soft-ground decision experiment. The repository has
   rigid height-field behavior and conservative soft-ground semantics. The
   fresh-process native-Terrain/localized-PBD runner, repeated-state evidence,
   M4 authorization binding and fail-closed adoption comparator are now
   implemented under [ADR 0018](../../decisions/0018-bound-m8-soft-ground-experiment.md).
   Local development-dispatch records `20260722T012625Z-aa9fb4db` and
   `20260722T012634Z-e9b2f5af` executed the current seed-812 modes on the same
   identified host. The accepted comparison digest
   `db6f10ebe146300d1ed76b597db49437070b9813dd693cf8bfa87b686a520ba5`
   retains rigid terrain: the rigid baseline reproduced exactly, while the PBD
   probe was non-reproducible, showed no rigid-wheel/PBD coupling and cost
   `23.3461` times the baseline median step duration. The raw rigid and PBD
   digests are respectively
   `ccc5c9b24c0fb11af8a6125a2421d2ae93c94ba12a26829cacb8eb493d3a563e`
   and `ba7de225e44b03bb300f9f37fbb0365e996424a72eea32d81d24094bcba752f2`.
   The gate is closed without adopting PBD or claiming calibrated soil physics.

## Visual Review Log

### 2026-07-12T17:48:33+01:00 — Unsatisfactory current-development diversity review

Verdict: `FAIL`; this is review evidence only and changes no object-batch
acceptance status.

The reviewer opened current Genesis overview renders generated from these fixed
development inputs:

- seed `101`, `dublin-raised-basement-terrace`;
- seed `202`, `tralee-multi-glazed-bungalow`; and
- seed `303`, `tralee-mature-tree-gravel`.

Although their manifests name different profile families and constraints, the
overview renders remained visually too similar to establish that the declared
residential forms, glazing, vegetation, gravel, access, and occlusion axes are
materially expressed in the runtime scene. This does not prove that the manifest
or generator is wrong; it proves that the current review portfolio cannot yet
support a diversity or scene-quality acceptance claim.

M8 remediation must identify whether the loss of distinction comes from scene
assembly, feature placement, runtime materialization, or camera coverage, then
provide controlled Genesis render comparisons in which each changed profile axis
is visibly and semantically inspectable. Do not replace this with profile tags,
manifest-only assertions, or a status change. Re-run independent visual review
after the corrected evidence is available.

The product requirements, M8 task, simulation architecture, and Decisions 0004
and 0005 remain authoritative. This document owns delivery order, current
acceptance state, and the evidence required to call an object batch
complete.

## Recovery From The Previous Plan

The previous tracker decomposed M8 into 41 implementation-oriented batches. It
put qualification schemas and a custom review renderer before a working 3D
environment and allowed acceptance to be inferred from narrow fixtures. That
ordering produced useful low-level code, but it also produced status claims
that were not supported by the business outcome.

The following prior statuses are invalidated:

- `QH-3`: the accepted images are schematic 2D projections of bounds and cannot
  establish model, mesh, material, UV, glass, lighting, LOD, collision, or scene
  quality;
- `GEO-1`: transform composition was accepted without non-commuting rotation
  cases and is not a correct general rigid transform;
- `GEO-2`: containment, support-contact, ray, and visibility interfaces named by
  the deliverable were not all implemented;
- `GEO-3`, `CMP-1`, `CMP-2`, and `CMP-3`: their implementations may be reused,
  but their acceptance depended on the invalid geometry foundation or did not
  culminate in a reviewed 3D scene;
- `SITE-1`: forbidden crossing overlaps, child edges leaving concave parents,
  and reversed elevation bands were accepted by the compiled contract;
- `SITE-2`: stored topology fields varied, but several fields did not cause the
  promised physical change and generated customer geometry could leave the
  sampled lot; and
- `SITE-3`: placement evidence checked IDs, material equality, and object
  centres, not complete bounds, support, float/embedment, clearance, route
  preservation, or the required coverage product.

`QH-1` and `QH-2` remain reusable support infrastructure. They do not constitute
an accepted 3D object batch. All other merged M8 code is prototype inventory:
keep it when it survives the outcome checks below, repair it when it is the
shortest route to the outcome, and remove it when it only supports the invalid
acceptance mechanism.

Git history preserves the previous tracker. Its checkboxes are not historical
evidence and must not be copied into this plan.

## Non-Negotiable 3D Evidence Contract

### What Counts As A 3D Model

A model counts only when all of the following are true:

1. Its geometry is present in the simulator-neutral scene specification.
2. The Genesis adapter materializes that same geometry as one or more runtime
   entities with stable semantic IDs.
3. Required review images are produced by a camera rendering those runtime 3D
   entities. A review render may use a diagnostic material override, but it may
   not substitute reconstructed rectangles, projected bounds, or separately
   authored illustration geometry.
4. Collision and cleanability overlays, where required, are derived from the
   representations actually used by runtime evaluation.
5. The model can be selected by semantic ID and inspected in the complete
   scene, not only as an unrelated fixture.

PNG or another raster output format is acceptable. The distinction is not the
file extension; it is whether a real 3D camera rendered the runtime geometry.

### What Never Counts

The following may be retained as optional diagnostics but cannot pass model or
scene visual acceptance:

- SVGs, plotting-library output, diagrams, floor plans, and top-down maps;
- orthographic or perspective-looking projections reconstructed from bounds;
- labels, manifests, requested tags, or review-record fields without an
  observable render;
- placeholder boxes presented as evidence for an asset family whose shape
  affects recognition, clearance, collision, or task geometry; and
- a high-detail source asset that is not the decimated runtime mesh loaded by
  Genesis.

### Required Review Outputs

Every changed model or assembly family has actual 3D front, rear, left, right,
top, bottom, and two opposing three-quarter views. Each view includes a metre
grid or known-scale robot/human reference. The review set also includes:

- a shaded neutral-material pass of the runtime mesh;
- an edge or wireframe pass derived from the runtime mesh;
- a surface-normal pass where the renderer supports it, otherwise an explicit
  `NOT_IMPLEMENTED` result that blocks the owning batch;
- semantic/member-ID and world-bounds overlays derived from compiled geometry;
- the active collision representation rendered over the visible runtime mesh;
- applicable anchors, support/contact regions, pane boundaries, cleanable
  regions, or task interaction envelopes; and
- at least one in-scene Genesis render using the batch's accepted review
  material and lighting profile.

Whole-site review includes street, overview, facade-normal, oblique,
robot-height, cleaning-head, side-access, and backyard cameras. These cameras
render the actual site; they are not different crops of a bounds drawing.

### Review Verdicts

Every criterion is `PASS`, `FAIL`, `NOT_IMPLEMENTED`, or `NOT_APPLICABLE`.
`PASS` requires that the inspected output exposes the property being judged.
For example, an untextured neutral render cannot pass UV quality, and a scene
without glass cannot pass glass quality. `NOT_IMPLEMENTED` blocks the owning
batch. `NOT_APPLICABLE` requires a factual reason and is valid only when the
review unit genuinely has no such property.

The implementing agent opens every required image at original detail and
records concrete observations. Repeated generic text such as "artifact opened
and inspected" is not an adequate review. A fresh agent context or human then
reviews the batch portfolio before its status changes to accepted.

## Execution Rules

Checkbox status is tri-state: `[x]` means independently accepted, `[-]` means
significantly started (at least roughly half of the implementation exists) but
still unfinished, incomplete, or unverified, and `[ ]` means less than half
implemented or not started. A `[-]` marker is progress visibility only and does
not satisfy a dependency or acceptance gate.

Give an implementing agent this instruction:

> Complete the first unaccepted M8 3D object batch whose dependencies are
> accepted. Start from its named objects, integrated demonstration, and actual
> Genesis 3D renders, then implement only the contracts needed to make that
> outcome valid,
> deterministic, and reusable. Do not use diagrams or bounds projections as 3D
> evidence. Do not mark the batch accepted yourself. Put implementation, tests,
> evidence, and documentation in reviewable PRs; after they merge, request a
> fresh visual and acceptance review. Stop at a named owner/external-authority
> blocker or when the batch is awaiting independent review.

Additional rules:

1. One object batch may use one or two coherent implementation PRs. Do not
   create a status-only PR that merely checks boxes.
2. `P1`-`P4` are the only foundation-plumbing batches. Each is exercised by a
   real 3D fixture and may not expand beyond the contracts named below. Every
   later implementation PR adds named residential 3D objects to the integrated
   scene and produces actual Genesis renders.
3. Every later PR must change an observable scene, task result, failure result,
   runtime budget, or review capability used by that demonstration.
4. Tests cover named adversarial classes, not only a large count of similar
   random cases. A sample count without a declared distribution and coverage
   partition is not acceptance evidence.
5. A configurable axis counts as implemented only when a controlled comparison
   proves that changing that axis changes the intended compiled geometry,
   relationship, material, collision, cleanability, or task truth while
   unrelated truth remains stable.
6. Every deliverable below has a direct test or inspected artifact. A green
   subset of acceptance checks cannot compensate for a missing deliverable.
7. Invalid scenes fail before Genesis materialization with stable reasons. The
   generator does not silently replace an unsupported form with a rectangle,
   flat plane, placeholder asset, or requested tag.
8. `just check` passes on every implementation PR. The batch demonstration and
   review commands also run in the PR and are recorded verbatim.
9. The batch status changes only in the independent acceptance review after
   implementation and evidence are merged.

## Delivery Map

There are four bounded foundation-plumbing batches followed by nine batches of
named 3D objects. The foundation batches repair the minimum shared paths needed
to build and trust the objects. They are not invitations to build another
framework. Every object batch adds visible runtime geometry to the same
integrated residential scene and makes it coherent with everything already
delivered.

Expected delivery is approximately 11 to 19 implementation PRs plus independent
visual acceptance reviews.

| Order | Objects added to the integrated scene | Depends on | Status |
| --- | --- | --- | --- |
| `P1` | Correct transforms, geometry, composition and spatial queries | current prototype | Accepted (2026-07-14) |
| `P2` | OpenUSD scene export, sidecar validation and Genesis stage import | `P1` | Accepted (2026-07-14) |
| `P3` | Actual Genesis runtime-mesh review and diagnostic renders | `P2` | Accepted (2026-07-14) |
| `P4` | Shared GLB-to-USD runtime asset, material, catalog and preparation path | `P3` | Accepted (2026-07-14) |
| `O1` | Terrain, active lot, road, footpath, verge, kerb, drains, foundation | `P1`-`P4` | Implemented; historical 2026-07-17 owner verdict retained; current integrated re-review pending |
| `O2` | House walls, facade apertures, roofs, gables, chimneys, gutters, downpipes, extensions | `O1` | Implemented; historical 2026-07-17 owner verdict retained; current integrated re-review pending |
| `O3` | Doors, thresholds, rectangular windows, frames, panes, sills, reveals, bays, porches | `O2` | Implemented and tested; current Genesis portfolio and independent batch review pending |
| `O4` | Shaped/projected/open windows, conservatory glazing, decorative members | `O3` | Implemented and tested; complete current review matrix and independent batch review pending |
| `O5` | Front lawns/beds, paths/drives, walls/fences/hedges, gates, steps/stairs, railings, retaining/lightwell objects | `O1`-`O4` | Implemented and tested; motion-backed route/retreat evidence and independent review pending |
| `O6` | Side/rear access, patios/decks, sheds, greenhouses, pergolas, raised beds, clotheslines, storage/compost, utilities, water exclusions | `O5` | Implemented and tested; motion/clearance evidence and independent review pending |
| `O7` | Trees, roots, canopies, shrubs, topiary, hedges, plants and pots | `O5`, `O6` | Implemented and tested; reachable-vegetation Genesis behavior and independent review pending |
| `O8` | Cars, bicycles, shovels, tyres, benches, tools, toys, furniture, hoses/cables and clutter; vans/bins optional | `O5`-`O7` | Implemented and tested at the 13-family acceptance boundary; accepted lock consumption, dynamics evidence and independent review pending |
| `BG-1` | Camera-visible basic rooms: curtains, floors/ceilings, partitions, lamps and furniture | `P4`, `O3`, `O4`, professional textures | Implemented; evidence delta and independent review pending |
| `O9` | Adjacent/rear houses and lots, neighbourhood roads, street furniture, poles, lights, signs and distant context | `O1`-`O8` | Substantially implemented; accepted assets, dynamic execution, tiering benchmark and independent review pending |

Task truth, collision roles, materials, placement validation, and performance
measurement are added with the objects that need them. They are not separate
implementation batches. Final suite qualification is a gate over the delivered
objects, not another feature batch.

## P1 — Geometry, Composition And Spatial Foundation

This batch owns only the mathematical and ownership contracts needed by every
later object. It uses a small actual 3D fixture containing nested boxes, a
pitched/gabled form, an extruded polygon, one scene-base height-map terrain and
an imported mesh.

Deliver:

- correct rigid-transform composition for points, vectors, normals and bounds;
- valid simple polygons/extrusions, elevation bands and containment/overlap;
- exact or explicitly conservative containment, distance/clearance,
  support-contact, ray and visibility queries required by later objects;
- named anchors for foundation/terrain, aperture/frame, door/step/path,
  gate/access and extension/house joins; and
- aggregate ownership supplied as input rather than reconstructed from
  semantic-ID prefixes.

Acceptance:

- [x] Sequential and composed transforms agree within `1e-6 m` for a declared
  matrix of non-commuting rotations, translations and nested geometry.
- [x] Crossing polygons, concave-parent escape, reversed elevation bands,
  malformed extrusions, unsupported exact queries, bad anchors and partial
  aggregate input fail with stable reasons.
- [x] Spatial results agree with independent numeric fixtures for every
  supported geometry form and declare conservative results explicitly.
- [x] The small fixture materializes in Genesis with the compiled transforms,
  IDs and bounds intact.
- [x] `just check` and the P1 fixture command pass.

### P1 independent acceptance — 2026-07-14

Verdict: `PASS`. The implementation and repaired real-Genesis evidence merged
in [PR #81](https://github.com/MRiabov/robot_cleaner/pull/81),
[PR #82](https://github.com/MRiabov/robot_cleaner/pull/82), and
[PR #83](https://github.com/MRiabov/robot_cleaner/pull/83). A fresh independent
reviewer reproduced `just render-m8-runtime-review p1-fixture`,
`just render-m8-p1-fixture`, the focused P1 tests (32 passed), and `just check`.
They rehashed the full 48-raster runtime portfolio at original 960 x 720 detail
and the direct fixture image. All hashes matched their manifests. The reviewed
v3 mapping binds five OpenUSD forms and the explicit native terrain input to
the actual Genesis entity names and observed AABBs; it does not use a dummy
terrain prim. See [the P1 review portfolio](../m8-p1-review-portfolio.md) for
the digest-bound evidence, visual observations, and P1-only freeze limitation.

This acceptance unblocks `P2` only. It does not accept P2 stage/import or
dynamics/contact parity, P3 runtime-review capability, or any residential
object batch.

## P2 — OpenUSD Delivery And Genesis Stage Import Foundation

This batch owns the one-way compiled 3D delivery boundary. It does not move
procedural, task, terrain, robot, or policy truth into USD.

Deliver:

- deterministic export of the validated P1 fixture to a generated OpenUSD stage
  and versioned sidecar mapping materialized-geometry semantic IDs and digests
  to stable root/child prim paths, interaction roles, and Genesis runtime
  locators;
- Genesis 1.2.2 stage loading for supported environment content, assembled with
  native `gs.morphs.Terrain` and the URDF robot without duplicated/disjoint
  geometry; the adapter may enumerate a mixed-role stage and use verified native
  primitive morphs instead of requiring one whole-stage `add_stage()` call.

Acceptance:

- [x] `usd-core` is locked through the selected Genesis USD dependency boundary;
  `pxr` imports exist only under `src/robot_cleaner/simulation/openusd/` and the
  Genesis adapter, and static tests reject boundary violations.
- [x] Two exports of nested non-commuting transforms, primitives/extrusions,
  imported mesh, collidable, dynamic and visual-only fixture content produce
  identical canonical stage-inventory and sidecar digests.
- [x] Every materialized fixture geometry ID maps reversibly to one semantic root
  prim; every child prim has one owner; and the sidecar names an unambiguous
  Genesis entity/subgeometry or visual-only locator, including batched context.
  Non-geometric IDs create no dummy prims. Neutral/USD/Genesis transforms,
  bounds, geometry, visibility and collision roles agree within declared
  tolerances; visual-only content has no rigid/contact/constraint state.
- [x] A neutral oriented box exported as `UsdGeom.Cube` remains native Genesis
  box collision and matches the existing `gs.morphs.Box` fixture for pose,
  dimensions, contacts, reset behavior, rendering, and build/step cost. Shared
  geometry-form primitive loading may remain; semantic-object bypasses may not.
- [x] Missing/extra prims, path collisions, stale references, unsupported USD
  features, sidecar changes, terrain/robot duplication, and parity mutations
  fail with stable reasons before review or policy use.
- [x] Cold/warm neutral compile, USD export/open and Genesis build/reset/step/
  render measurements record time, memory, artifact bytes and
  prim/entity/mesh/material counts within checked-in fixture budgets.
- [x] `just check` and the USD parity command pass.

### P2 independent acceptance — 2026-07-14

Verdict: `PASS`. The implementation and evidence merged in
[PR #85](https://github.com/MRiabov/robot_cleaner/pull/85) at
`7e8e1050b11097e1456694ac125184fbdd0a4b61`. A fresh independent reviewer used
a clean detached checkout of that merge commit and reproduced
`just check-m8-p2-usd-parity`, focused OpenUSD/Genesis tests (17 passed), and
`just check`. The reviewer observed identical cold/warm stage and sidecar
digests, an AABB maximum error of `1.985e-7 m`, a non-collidable visual-only
member with zero contacts, native `UsdGeom.Cube`/`gs.morphs.Box` pose/contact/
reset parity, and a five-entity USD fixture integrated with native terrain and
the actual URDF robot without duplication. Cold/warm scoped RSS growth was
980,578,304/261,877,760 bytes, within the unchanged 3 GiB budget.

The reviewer opened the original-detail P2 Genesis stage, native-box, and
native-terrain-plus-URDF rasters; no schematic, blank, floating, or duplicate
geometry defect was found. Because P2 changed the sidecar digest, they also
opened and rehashed all 48 reissued P1 rasters plus the direct fixture; all
manifest digests matched. See [the P2 parity evidence](../m8-p2-openusd-parity.md)
for the digest-bound report and visual observations.

This acceptance unblocks `P3` only. It does not accept P3 review capability,
P4 materials/assets, or any residential object batch.

## P3 — Actual Genesis 3D Review Foundation

This batch owns only how agents inspect the real runtime geometry delivered
through P2.

Deliver:

- actual Genesis camera rendering of runtime entities selected by semantic ID;
- orthographic, opposing three-quarter and integrated-scene camera control;
- shaded, edge/wireframe, normal, semantic/member, bounds, collision and
  applicable task-overlay passes derived from the runtime geometry;
- `PASS`, `FAIL`, `NOT_IMPLEMENTED` and `NOT_APPLICABLE` review verdicts; and
- demotion of existing bounds-projection images and review records to
  debug-only artifacts that cannot satisfy qualification.

Acceptance:

- [x] `just render-m8-runtime-review <scene-id>` writes real 3D renders and a
  manifest mapping neutral IDs through USD prims to Genesis entities/visuals and
  runtime digests.
- [x] An injected diagram or reconstructed-bounds image is rejected as model
  evidence.
- [x] Deliberately inverted normals, floating/intersecting geometry, wrong
  scale and bad collision fit are visible in the appropriate pass and fail
  review.
- [x] A neutral fixture cannot pass material/UV, glass, lighting or LOD criteria
  that its images do not expose.
- [x] A fresh reviewer inspects the full fixture set at original detail and
  records specific observations.
- [x] `just check` and the runtime-review command pass.

### P3 independent acceptance — 2026-07-14

Verdict: `PASS`. The calibrated orthographic-equivalent repair merged in
[PR #88](https://github.com/MRiabov/robot_cleaner/pull/88) at
`43d4f57b311b304abe2b9cce354379f8936a5cee`. A fresh independent reviewer used
a clean detached checkout of that exact merge, ran `just check`, the named
P3/debug suite (11 passed), `just render-m8-runtime-review p1-fixture`, and the
defect portfolio command. They rehashed and opened all 48 fixture rasters plus
all five defect rasters at original 960×720 detail.

The reviewer verified actual Genesis camera provenance, the P2-to-Genesis
mapping and P1 AABB error of `1.984720663372741e-7 m`, and rejected no visual
defect. The six elevations are explicitly calibrated
`ORTHOGRAPHIC_EQUIVALENT_PINHOLE` cameras: 2,000 m distance, 0.35° FOV,
4,000 m far plane, 12 m reviewed depth, and maximum scale variation
`0.006036217303822937` (<0.7%). The opposing three-quarter views remain actual
perspective pinhole cameras. The independent v5 run recorded artifact-bound
evidence `e45f29aab01da7328c415754e35752e5daf4b94002456c80a23c847dbd7d14c2`
and canonical camera-calibration digest
`36e90d68ae2a4859eeefeee82e50af0d22cbf84bfd1a1408bd381c65b`.

This acceptance unblocks `P4` only. It does not accept P4 assets/materials or
any residential object batch.

## P4 — Runtime Mesh And Material Foundation

This batch owns the shared data path used by later procedural and imported
objects. It does not curate the complete residential asset pack.

Deliver:

- versioned runtime-mesh and surface/material catalog entries with stable
  provenance, units, orientation, origin, UV/material references and hashes;
- deterministic GLB normalization, decimation and texture preparation using a
  tiny license-safe fixture;
- deterministic derivation of a referenced USD asset layer from each normalized
  GLB, preserving geometry counts, bounds, transforms, UVs, material slots and
  source/derived hashes without a separately authored mesh;
- low-resolution facade, roof, glass, hard-ground, soft-ground and neutral
  diagnostic materials sufficient for the first object batches;
- explicit runtime-mesh, bounded-proxy or no-collision selection by interaction
  role; and
- deterministic `ci_fast`, `review` and `perception_eval` profile manifests
  that later batches extend rather than replace.

Acceptance:

- [x] The same prepared fixture GLB is rendered by Genesis, inspected in P3 and
  used for collision unless its catalog explicitly selects a measured proxy;
  the integrated scene references its generated USD asset layer rather than
  copying or independently remodelling it.
- [x] Repeated asset-layer and composed-stage builds preserve asset references/
  any parity-approved instances, declared variant and LOD selection, material
  binding, prim mapping, and canonical inventory digests.
- [x] High-detail source meshes cannot reach Genesis; changed hashes, unknown
  license, invalid units/orientation, missing UV/material data and over-budget
  outputs fail before materialization.
- [x] Material/UV and collision verdicts are based on actual fixture renders
  that expose those properties.
- [x] Reprocessing identical inputs produces identical runtime hashes and
  manifests.
- [x] `just check`, preparation, Genesis render and collision fixture commands
  pass.

### P4 independent acceptance — 2026-07-14

Verdict: `PASS`. The implementation and evidence merged in
[PR #90](https://github.com/MRiabov/robot_cleaner/pull/90) at
`699a228221f0df29ddc6c3dafb963c8c261d993b`. A fresh reviewer used a clean,
detached checkout of that exact merge. They passed `just check`, the named
preparation/CLI suite (6 passed), and the named Genesis suite (3 passed). The
repository CI for the exact merge also passed Python quality (244 tests),
Genesis CPU integration (26 tests), Genesis rendering, and GitGuardian.

The reviewer reproduced the local fixture under
`/tmp/m8-p4-independent-20260714`: a 192-triangle source prepared to an
8-vertex, 12-triangle metres/Z-up runtime GLB with one material slot and UVs.
They independently rehashed the runtime GLB
`72b1dc3de61e24438bfa44387335b973002c80680ed3765bc9ea2b832b2c1ef2`,
the generated USD layer
`6f7df4425402b02dc68871fee1f15b531856d3ca334406bac9ee8f77be5ab6a8`,
and all 18 original 960×720 review images in manifest
`fe79f08cc8fc76ca530c45358a4324af4fe8f39e86993c579e761e881d8d53f9`.
The direct GLB and validated-reference Genesis images were byte- and
pixel-identical, each with digest
`f4712652ace192be975c6dcb749bb8f1f0fb1fded4acd1099c8ba77092aee723`.

The reviewer opened all 18 front/side/north-east review passes and both
direct/reference images at original detail. They found the textured low-LOD
fixture intact and grounded, with continuous UV-bearing checker texture;
matching semantic/collision silhouettes; closed normal/edge forms; matching
metres-space bounds; and no blank, floating, duplicate, detached-shard, or
collision-fit defect. They also verified that OpenUSD-reference validation
remains inside the OpenUSD boundary and that Genesis receives only the exact
hash-bound runtime GLB. Native Genesis rendering of a referenced mesh beneath
an Xform remains an explicit known limitation, not an acceptance claim.

This acceptance unblocks `O1` only. It does not accept any terrain, house,
window, material-quality, residential-asset, or later object batch.

## Object-Batch Acceptance Contract

Every `O1`-`O9` batch must satisfy all of these rules in addition to its named
object requirements:

1. The new objects appear as real 3D runtime geometry in the neutral scene and
   generated USD stage and Genesis, with stable semantic IDs and prim mappings.
2. Actual Genesis street/overview, two three-quarter, robot-height, and relevant
   close-up views show the objects integrated with every earlier batch.
3. The batch supplies a recognisable low-resolution visual form and appropriate
   materials now. It does not defer all visible quality to a later rendering
   framework.
4. Full geometry—not only centres or tags—proves placement, attachment,
   containment, support, clearance, collision, and task relationships that
   apply to the objects.
5. Changing a supported configuration axis causes the intended physical change
   in a controlled comparison.
6. At least one deliberate invalid placement or relationship fails with a
   stable reason before Genesis.
7. The implementing agent inspects all new and integrated views; a fresh agent
   or human accepts the batch.
8. `just check`, the batch render command, and its object-specific integration
   tests pass.
9. From `O5` onward, any geometry or task change that can affect a qualified
   spawn reruns spawn support, stability, clearance, boundary and route/retreat
   qualification. Failure invalidates the scene or candidate with a stable
   reason; it never moves the robot implicitly.

## O1 — Terrain And Street Base Objects

Add these 3D objects:

- exactly one canonical scene-wide collision-bearing height map and exactly one
  native Genesis `gs.morphs.Terrain` entity spanning the declared ground
  footprint;
- explicit public, active-lot and neighbouring surface/material regions on that
  one map;
- road, footpath, grass verge, kerb and driveway crossing;
- drains or gratings where selected; and
- house foundation/support slab attached to the terrain datum.

Make them coherent by deriving street-to-lot orientation, frontage, ownership,
elevation, joins, and task boundary from one sampled site. Road, footpath,
verge, lots, drives, paths, lawns, dirt, gravel and garden ground are regions of
the single final height map, never separate terrains, ground planes, or
supporting boxes. Genesis terrain profiles supply continuous uneven-ground
relief that is deterministically blended into that final map; do not hand-
author competing grass relief algorithms. The house, garden/front-yard/backyard
trees and every placed object in later batches compose and ground on top.
Kerbs, drains, retaining faces, steps, and other multi-valued forms are explicit
joined geometry with no duplicate hidden support.

The ordinary default records `road_height = base_height`, samples
`signed_house_offset` from a versioned zero-centred truncated normal
distribution with default `sigma = 0.5 m` and bounds `[-1.5 m, +1.5 m]`, sets
`house_pad_height = base_height + signed_house_offset`, and smoothly
interpolates between those endpoint-preserved datums using quintic smoothstep
`s(t) = 6t^5 - 15t^4 + 10t^3`. Concrete, grass, gravel,
dirt and other surfaces use distinct deterministic recorded relief/noise
parameters. The sampled site also owns a signed frontage fall axis from its stable
primary-frontage house-pad datum to the frontage road datum. Positive grade
means the house starts above the road; negative grade means it starts below.
Materialize signed near-level through `30-degree` road-facing macro grades while
the house itself remains level and plumb. Foundations remain level or stepped;
lawns, drives, paths, landings, stairs, terraces and retaining structures
compose the elevation change. No case exceeds
`abs(house_pad_height - road_height) = 1.5 m`; steep cases use a shorter run or
structural transitions and must not stretch the entire frontage into a cliff.
Requested grade, realized macro grade, local grade, cross-slope and the cap are
separate evidence fields. Fixed coverage profiles may condition the sign, grade
band and transition form to meet declared suite strata, but they keep the same
elevation bound and record that conditioning rather than claiming an
unconditioned default sample.

Batch-specific acceptance:

- [-] Every fixed and generated scene manifest contains one scene-base height-
  map ID/digest and materializes exactly one native Genesis `Terrain`. Mutation
  cases adding a second terrain, per-region terrain, ground plane, supporting
  box, incomplete map coverage, or overlapping support fail with stable reasons.
- [-] Fixed ordinary seeds prove the bounded centre-biased signed-offset
  distribution, exact road/house-pad endpoints, smooth interpolation and
  physically distinct deterministic concrete, grass, gravel and dirt relief in
  the same final height map.
- [-] Flat, sloped, cross-sloped, uneven grass, gravel/dirt, cambered drive and
  mixed-edge fixed cases render as actual 3D ground and provide matching height,
  normal, grade, roughness, ownership, and support evidence.
- [-] Fixed `-30`, `-12`, `-3`, `3`, `12`, and requested-`30-degree` frontage
  cases pass the terrain checklist. Actual Genesis road-facing and
  side-elevation reviews show all declared datums, realized signed macro/local
  grades, the `|1.5 m|` steep-rise cap, and joins; the requested-`30-degree`
  case uses coherent stepped, terraced or retained geometry and never a
  fabricated traversable planar ramp.
- [-] Foundation and public/customer ground joins have no visible crack, false
  ramp, unexplained overlap, or floating edge beyond recorded tolerance.
- [-] Full bounds keep customer and public ground ownership distinct.
- [-] One terrain case changes a drive or mast-support decision relative to a
  flat approximation.

### O1 historical independent acceptance — 2026-07-17

Verdict: `PASS`. The accepted implementation is merged revision
`2ca30a829313f3a2810b113ef2566e81574757b7` from
[PR #128](https://github.com/MRiabov/robot_cleaner/pull/128). A fresh reviewer
created a separate worktree from that exact `origin/main` revision and did not
use the implementer's verdict as acceptance evidence.

The reviewer independently rehashed all 1,105 image entries in the 13 visual
and 13 rigid manifests retained under
`artifacts/milestone-8/o1-independent-20260717`; all matched. The manifest-bound
image set is part of a retained visual/rigid artifact tree whose digest was
`e9f2fe443a8b7cc105638592ccd3fd45f4046e8276cb5ba219a88af3b64e3153`,
and the positive terrain-case portfolio digest was
`61e77375579b9b4471e164072aa19019a437747aad6238fa9b9e9ef5111633d5`.
All 13 visual/rigid pairs used the same scene-specification digest, and fresh
materialization from the audited merged code reproduced all 13 visual scene
digests exactly. The two no-drive seeds retained the required road and customer
entrance path while omitting the optional driveway/crossing pair.

The reviewer opened the original-resolution shaded sheets, all prescribed
normal/edge/semantic-ID/world-bounds join sheets, and every rigid-collision
sheet. The seven terrain families and six signed-grade cases expose the actual
Genesis terrain, road, footpath, verge/kerb, drains where selected, customer
access, foundation, steps/supports, retained fills and terraces. Concrete,
grass, soil/dirt and compact/gravel appearance remain distinguishable. The
signed `3`-degree cases are continuous, the signed `12`-degree cases use the
declared stepped transition, and the requested signed `30`-degree cases retain
the `1.5 m` cap with explicit stairs, terraces and retaining members rather than
a fabricated whole-site ramp. The visual and rigid views agree: no crack,
floating edge, detached member, false ramp, unexplained overlap, missing
collision member or collision-only obstruction was found. The native Genesis
terrain inertial-fallback warning remains diagnostic only; it does not replace
or weaken the inspected collision evidence.

Shared object-batch contract verdicts:

| Criterion | Verdict | Independent evidence |
| --- | --- | --- |
| Runtime geometry, USD, Genesis identities/mapping | `PASS` | Reproduced 13 current-revision scene digests; visual manifests bind stage/sidecar inventories and stable runtime mappings. |
| Required integrated camera coverage | `PASS` | Each case has 14 actual Genesis views including street overview, opposing obliques, robot height and both relevant join close-ups. |
| Recognisable form and materials | `PASS` | Original-detail shaded review exposes the O1 assemblies and distinct natural/hard-ground materials. |
| Full placement/support/collision relationships | `PASS` | Height/normal/grade/roughness/ownership/support evidence and paired rigid portfolios expose the complete joins and support members. |
| Supported-axis physical change | `PASS` | Flat, longitudinal, cross-slope, uneven, gravel/dirt, cambered, mixed-edge and signed-grade cases visibly and numerically differ. |
| Stable invalid relationship | `PASS` | Mutation and missing-required-member tests fail closed with stable O1/terrain reasons before Genesis materialization. |
| Implementer plus fresh acceptance inspection | `PASS` | The historical implementer record and this separate merged-revision review are distinct. |
| Required checks, render path and integration tests | `PASS` | `just check`, 5 focused no-drive/export/CLI tests, 20 terrain-evidence tests, 5 canonical Genesis street-base tests and the isolated terrain-profile rejection test passed. Retained full render outputs rehash and reproduce current scene digests. |
| O5+ spawn rerun rule | `NOT_APPLICABLE` | O1 precedes the O5 qualified-spawn boundary. |

This acceptance unblocks `O2` only. It does not accept any house, door, window,
garden-access, vegetation, imported-asset, neighbourhood, task-truth or final
M8 batch, and it does not begin O2 work.

## O2 — House Structural Objects

Current implementation and acceptance evidence are recorded in
[the O2 structural-house review](../m8-o2-visual-review.md). The product owner
accepted the corrected current revision as-is on 2026-07-17. This accepts only
the structural O2 scope below; detailed doors, glazing, vegetation, assets,
neighbourhood context, task truth, and `M8-FINAL` remain owned by later batches.

The v8 extension-clearance portfolio was rejected after review exposed an
aperture-composition defect: its adjoining two-storey house was blank and its
extensions had only one visible window. The v9 remediation adds profile-driven
extension windows and glazed doors plus adjoining-house front/rear apertures.
Its fresh portfolio is implementation evidence only and still requires an
independent verdict.

Add these 3D objects:

- foundation-connected front, side and rear walls with real apertures;
- pitched, hipped and bounded flat-roof forms where supported;
- gables, roof edges, fascia/soffit where visible;
- chimneys and pots;
- gutters and downpipes; and
- rear/side extensions and their roofs.

Make them coherent as a house-owned structural tree attached to the O1
foundation. Terrace, semi-detached, detached and bungalow configurations must
physically change wall sharing, width, storeys, roof and placement rather than
recording a different label beside the same shell.

Batch-specific acceptance:

- [-] Four fixed settlement forms are recognisable in actual Genesis renders
  from front, rear and oblique views.
- [-] Walls are not solid behind declared apertures, roofs cover their owning
  walls, gables are watertight, extensions attach to the house, and drainage
  members follow valid roof/facade edges.
- [-] Lot width, depth, setback, corner condition, house form and placement each
  cause the intended physical geometry change.
- [-] Complete house bounds remain coherent with the O1 lot and foundation.

### O1/O2 historical product-owner acceptance — 2026-07-17

Historical verdict: `PASS` for O1 and O2 at the audited revision. The product
owner explicitly accepted both
batches as-is after reviewing the corrected structural-house evidence. The
accepted implementation head is
`64cff1a3f5622c90a5bf461712da2b789b92e3ac`, which includes the final v9 terrain
material-origin correction and its focused actual-Genesis review. This owner
verdict restores O1 acceptance after the intervening road, reference-ground,
corner-road, and raster-axis corrections, and accepts the integrated O2
structural implementation recorded in the linked review.

The historical acceptance was deliberately narrow. It did not accept O3 window/door
surface realism or articulation, O4 projected glazing, O5-O9 site contents,
motion-dependent spawn/task evidence, or `M8-FINAL`. Those remain subject to
their own implementation and acceptance gates. It also does not establish
current integrated O1/O2 acceptance after later terrain, material, scene,
asset, adapter and runtime changes; the current-revision re-review recorded in
the implementation audit remains open.

## O3 — Doors And Base Window Objects

Add these 3D objects:

- entrance and side/rear doors, frames, thresholds and door glazing;
- rectangular facade openings;
- outer frames, mullions, transoms and rectangular panes;
- deterministic pane-surface appearance variants spanning ordinary soiling and
  multiple abnormal-soiling severity bands, including localized adhered
  contamination such as bird-dropping-like deposits;
- weighted unequal vertical subdivisions with physically off-centre mullions;
- reveals, sills and lintels;
- rectangular bay windows; and
- porches and canopies around supported entrances.

Make them coherent with O2 apertures and expose threshold/approach anchors that
O5 will connect to access geometry. Each pane has exact pane-local geometry,
site transform, outward normal, approach vector, facade/window ownership,
stable identity and cleanability state.

Soiling is policy-visible scene appearance and versioned task/evaluator truth,
not a dirt-removal physics claim. Each variant records the generation seed,
soiling class and severity, affected pane, pane-local region boxes, and whether
the authored case expects ordinary recleaning or permits
`extra_scrub_required`. The visual material or overlay must remain attached to
the correct pane through OpenUSD and Genesis rendering and must be visible from
the relevant robot cameras under the declared lighting/viewpoint cases. Labels,
severity and expected treatment remain outside policy-visible observations.
M8 may author multiple deposits on a pane, but it does not pre-authorize a
model request: the later policy may activate only one wholly cleanable box of
at most 25% pane area at a time under Decision 0011.

The canted-bay implementation now provides a profile-driven one- or two-storey
front projection. Each level has a broad centre window, two windows on exact
45-degree return walls, masonry bands, exterior frames and a flat cap. The bay
is aligned to an existing facade aperture rather than placed over an unrelated
solid wall. Current implementation evidence and its non-acceptance boundary are
recorded in [the canted-bay task](m8-canted-bay-windows.md).

Irish masonry-envelope correction — 2026-07-18: customer-house exterior walls
use a 300 mm assembly depth. Rectangular-window stone sills are 160 mm thick and
derive their 500 mm horizontal depth from that wall thickness, spanning the
complete recessed lower frame instead of exposing a wall strip in oblique
views.

Door-profile and transparency correction — 2026-07-18: main-house front, rear
and side doors now use distinct paired-upper-light, full-light and asymmetric
narrow-light leaf assemblies. Glazed rear-extension access uses the full-light
form in paired French-door or two-track sliding-patio arrangements selected by
the reference family. Solid leaf panels/rails and glass are separately authored,
non-overlapping regions, so transparent glass no longer reveals an opaque timber
slab directly behind it. Existing door, threshold and first-glazing stable IDs
are retained.

Batch-specific acceptance:

- [-] Actual close-up and in-scene renders visibly show apertures, frames,
  panes, reveals, sills, thresholds, bays and porches at correct scale.
- [-] Pane partitions close their openings within tolerance and never occupy
  solid wall.
- [-] Door/threshold and window/facade connections fail when displaced,
  reversed, ownerless or intersecting.
- [-] At least two target windows and four cleanable panes can be selected from
  a nominal integrated house without using hand-authored reachability booleans
  as authority.
- [-] Controlled actual-Genesis comparisons visibly distinguish ordinary,
  moderate and heavy abnormal-soiling cases, including a localized adhered
  case, while unchanged pane geometry, camera calibration and unrelated scene
  truth remain stable.
- [-] Soiling truth round-trips with stable pane identity, pane-frame boxes,
  severity and expected treatment; mutations reject off-pane/non-finite boxes,
  policy-visible records do not receive those privileged fields, and the
  evidence makes no real dirt-removal or cleaning-quality claim.

## O4 — Complex Window And Glazing Objects

Add these 3D objects:

- arched/segmental, circular/elliptical, triangular/gable, trapezoidal and other
  supported bounded opening/frame/pane forms;
- unequal, transom/fanlight, picture-surround and irregular subdivisions;
- angled/box/bow bays, corner/oriel windows, dormers, clerestories and
  above-extension glazing;
- fixed and open casements with geometry-derived motion envelopes;
- conservatory glazing and other multi-plane assemblies;
- true divided lights and exterior applied/bonded/removable strips; and
- between-glass strips and printed visual grids.

Make them coherent with O2/O3 ownership and cleaning semantics. Exterior
members are physical and split cleanable regions after cleaning-head clearance;
internal/printed grids do not invent collision. Open-member envelopes are
computed from supported transforms without assuming a Genesis sweep API.

The canted-bay side panes retain their independent 45-degree transforms through
the O4 OpenUSD/Genesis review path. The product owner accepted this feature on
2026-07-17 after reviewing the corrected masonry-led one-storey, two-storey and
fuller-glazing variants. That verdict accepts the canted-bay feature only; it
does not accept the remaining O3 or O4 batch scope.

Batch-specific acceptance:

- [-] Actual close-up and cleaning-head renders expose every supported shape,
  subdivision, projection, state and decorative physical class.
- [-] Non-rectangular and multi-plane panes retain separate exact boundaries,
  transforms and normals through cleaning-policy input.
- [-] Cleaning paths never cross exterior members; narrow residual islands
  produce stable skip/manual outcomes; internal grids leave continuous exterior
  glass.
- [-] Unsupported geometry fails explicitly and never becomes a rectangle.

### Canted-bay feature product-owner acceptance — 2026-07-17

Verdict: `PASS` for the canted-bay feature implemented by
[PR #146](https://github.com/MRiabov/robot_cleaner/pull/146). The product owner
accepted the corrected feature after reviewing its final actual-Genesis
portfolios. The accepted scope includes:

- profile-controlled one- and two-storey canted bays;
- a masonry shell with brick aprons, heads, side piers and continuous corner
  piers around three discrete window openings per storey;
- exact 45-degree return walls and independently transformed side panes;
- `punched` and fuller-glazing window treatments that both retain masonry;
- a 0.5–0.7 m house-corner reveal and complete facade containment; and
- replacement of the backing facade window assembly by the bay aperture,
  without a concealed duplicate window.

The implementation and reviewed Kinematic Genesis evidence are recorded in
[the canted-bay task](m8-canted-bay-windows.md). This feature verdict does not
accept O3 or O4 as complete batches: their remaining door, window-form,
articulation, cleaning-clearance, negative-path and integrated acceptance gates
remain open. The historical O1/O2 verdict remains recorded above, while their
current integrated re-review remains open.

### O4 operable-window corrective-slice acceptance — 2026-07-17

Status: `SLICE_ACCEPTED_BY_PRODUCT_OWNER`. The product owner explicitly accepted
the operable-window corrective work after reviewing its implementation and
evidence. This narrow verdict does not accept the complete O4 batch or satisfy
its O3 dependency.

Draft [PR #147](https://github.com/MRiabov/robot_cleaner/pull/147) at
`706c4cf430a68456bd6c0bcf502c2adf4f6c67a5` is stacked on the still-unaccepted
O3 [PR #143](https://github.com/MRiabov/robot_cleaner/pull/143). Merge order is
O3 first, then rebase and retarget PR #147 to `main` before O4 review. The slice
implements a dedicated `dublin-operable-windows` profile with:

- one side-hung casement, one top-hung awning section and one vertically
  sliding sash;
- stable-ID substitution of each open pane, with no closed flat pane retained
  underneath the open leaf;
- paired restrictor stays on hinged leaves, paired balance channels on the
  vertical sash, a hard 90-degree hinged ceiling and smaller declared mechanism
  limits where applicable;
- complete moving sash frames on an outward Y track wholly ahead of the fixed
  frame, plus a fixed four-sided rebate/channel showing where each hinged sash
  seats when closed; and
- `do-not-clean` treatment and removal from pane/task truth for every assembly
  containing an open section.

The reviewed clipping correction is enforced on geometry bounds, not hidden by
camera placement: sampled closed-to-open pane and sash-frame bounds remain
strictly in front of the fixed-frame front plane. The deterministic motion path
updates only selected kinematic visual vertices in one built Genesis scene;
the fixed frame and rebate remain stationary while the sash and restrictor
geometry follow their derived intermediate transforms.

Local development evidence was regenerated after that correction:

- `just render-m8-o4-complex-glazing 801 dublin-operable-windows
  /tmp/m8-o4-operable-review-rebate-20260717` produced 85 diagnostic images plus
  the overview at 960 by 720 in 60.04 seconds with 924,620 KiB peak RSS. Every
  shaded, semantic-ID, collision-colour, normal and edge image was inspected at
  native resolution.
- `just render-m8-o4-operable-motion 801 dublin-operable-windows
  /tmp/m8-o4-operable-motion-20260717` produced three 48-frame, 960-by-720 MP4s
  and three closed/mid/open frame strips in 24.84 seconds with 1,205,124 KiB
  peak RSS. All strips and eight evenly spaced decoded frames per video were
  inspected; no clipping, stale closed pane or detached moving support was
  observed.

Validation at the recorded head includes `just check`, the Genesis lifecycle
boundary (`init=1`, `scene=1`, `build=1`), 25 focused general tests, and one
focused Genesis review test. The render and motion manifests label this evidence
`FAST_KINEMATIC_VISUAL`: it establishes geometry, transforms, composition and
attachment visibility only. It does not prove physical joints, forces,
friction, collision, contact, dynamics, navigation, cleaning or policy
behavior.

Product-owner verdict: `PASS` for the operable-window corrective slice at
`706c4cf430a68456bd6c0bcf502c2adf4f6c67a5`, including stable-ID open-leaf
substitution, outward-track/rebate geometry, attached restrictor/balance
hardware, the 90-degree ceiling, vertical-sash motion and the reviewed static
and MP4 evidence.

This acceptance does not complete shaped-window breadth, every subdivision and
projected-glazing family, conservatory/decorative-member acceptance, or the full
required O4 review matrix. O4 therefore remains `[-]` and unaccepted overall.

Post-acceptance reference follow-up — 2026-07-18: the side-hung leaf now uses
the narrow light of an uneven 68/32 subdivision and hinges at that light's outer
edge; the wider neighbouring light carries the top-hung example. The vertical
sash moved to the lower section of a structurally stacked sash window. Tralee
reference 07's visible Georgian-style inner grids are compiled into the fixed
picture-and-sidelight window in both that reference profile and the dedicated
O4 review profile. Their bars are stable-ID, between-glass,
`KINEMATIC_VISUAL`, non-colliding members and do not split pane surfaces or task
truth. The O4 Genesis portfolio adds a front-on decorative-grid close-up. This
extends the accepted corrective slice but does not change the broader O4
`[-]` verdict.

The dedicated O4 review scene deliberately emits four ground-level window
positions plus the normal rear/side assemblies. Its visible portfolio therefore
includes unequal 68/32, picture-with-sidelights, three-light and four-light
groups without shrinking openings below the facade-capacity limit. This is
review coverage, not a claim that one photographed house contains every Irish
window family.

## O5 — Front-Garden And Access Objects

Add these 3D objects:

- lawns and planted/soil beds with edging;
- stone/concrete/paving/gravel/dirt paths and driveways;
- front and side walls, fences and hedges;
- pedestrian, driveway and side gates;
- entrance steps/stairs, landings, ramps and railings;
- retaining walls/edges and lower-ground lightwells; and
- front pots/planters and fixed facade/access fixtures.

Make them coherent with the O1 terrain/lot, O2 facade, and O3 doors. Region
subdivision owns complete geometry and surfaces; paths join gates to thresholds;
boundaries follow the lot; steps join actual elevation bands; required access
preserves robot clearance. This batch introduces qualified robot spawn
candidates and the deterministic default: each is anchored to the access/ground
geometry and carries the complete M8 spawn contract rather than an unvalidated
point or route label.

Batch-specific acceptance:

- [-] At-grade, raised-ground-floor, lower-ground/basement, split-level,
  shallow-setback and deep-setback scenes are legible in actual 3D views.
- [-] `no drive` removes driveway geometry; gate, wall, hedge, path and stair
  configuration changes alter physical geometry and route evidence.
- [-] Full bounds/support checks reject objects outside their region, floating
  planters, disconnected paths, blocked nominal access and incoherent stairs.
- [-] The nominal scene has at least one stable-ID spawn whose
  `T_site_chassis`, robot revision and complete initial state pass full-robot
  support, stability, unintended-contact, boundary and route/retreat checks;
  deterministic selection names one default.
- [-] A nominal route from O1 entry through a gate/path to two O3/O4 approach
  poses and back to a safe pose begins at that qualified spawn and is
  geometrically valid.

Implementation handoff (updated 2026-07-18): branch
`feature/m8-o5-o6-completion`
implements the O5 assemblies, qualified-spawn/default contract, two-approach
front route, retreat/safe-completion truth, full owner/support validation, and
the actual-Genesis visual-review command `just render-m8-o5-front-garden-access`.
Access contract `m8-o5-o6-access-v8` records each spawn check as
`DETERMINISTIC_SCENE_PREFLIGHT`. Sampler `m8-o5-frontage-spawn-v2` derives a
local frame from the generated street, front door and entrance path, then uses
a separately recorded seed to sample position and route-facing yaw. It rotates
the complete chassis and represented wheel footprints, rejects stay/no-go and
non-support collider overlap, and retains either the first bounded candidate
with an executable front route or an explicit blocked outcome. There is no
fixed slab, world-space spawn, or minimum-tilt ranking.

Each wheel queries only the neutral heightfield during source selection;
separate generated lawn, path, step, structure and object colliders remain
clearance obstacles rather than hidden support assumptions. Runtime
materialization preserves the selected XY and route truth while refining reset
Z, attitude, support gaps and stability evidence against the realized O1
heightfield. A support plane is fitted through the four represented M3 wheel
centres and lifted only enough to prevent penetration; every recorded wheel gap
must remain at or below the unchanged `0.01 m` threshold. Natural roll and pitch
are retained and judged only by the existing stability gate. The complete
source state declares the M3 travel pose, including `mast.elevation=0.26 rad`,
before qualification.

Revision v4 also replaces the former fixed diagonal with deterministic planar
search over chassis-level obstacles. It stages before non-traversable entrance
steps, selects collision-clear window poses, routes around vehicles and grade
barriers with a `0.12 m` swept-body margin, returns to the qualified spawn, and
emits `OBSTACLE_BLOCKED` for procedurally sealed sites. Roof, glazing, canopy
and other overhead/detail bounds are intentionally excluded from the chassis
projection; their independent mast/visibility constraints remain owned by the
corresponding task contracts.

`just qualify-m8-o5-rigid-spawn` supplies standalone rigid evidence through the
motion-capable M3-R1 path. The corrected seed-0 source records spawn seed
`4133136969219323816`, position `(5.527455, 2.679739, 1.221851) m`, wheel gaps
`(0.005, 0.0, 0.0, 0.005) m`, and the `0.26 rad` elevation. Three resets keep
all four wheels geometrically supported, observe meaningful force at three
wheels, report no unintended robot contact, stay in-region, and remain below
`0.009337 m/s` planar and `0.036780 rad/s` angular speed. The same sampler also
materializes distinct Dublin and Tralee poses, including nonzero roll/pitch,
without an uprightness requirement. The local review manifest and settle video are beneath
`artifacts/review/m8-m3-randomized-front-spawn/o5-rigid/`.
This evidence does not claim route execution, mast deployment, policy behavior,
or collision with site objects outside the reset neighbourhood, and independent
owner review remains required before acceptance.
The review manifest is written to
`artifacts/milestone-8/o5-front-garden-access/o5-runtime-review-manifest.json`;
the inspected seed-0 portfolio maps 357 collision-disabled kinematic visual
entities. Internal visual QA found the dedicated garden/gate shaded,
semantic-ID, collision-role, normal, edge, and world-bounds passes readable.
This is implementation evidence only: the batch remains **Not accepted** until
independent owner review, and the visual renderer explicitly leaves collision,
contact, support, stability, navigation, dynamics, and policy behavior
`NOT_EVALUATED`.

Corrective frontage contract (2026-07-18): a front pedestrian gate and a side-
passage gate are separate stable-ID hinged assemblies. The front gate owns a
pedestrian path beside, never inside, the driveway; the side gate spans the
usable passage with fixed infill rather than being reused as the front entrance.
Long side-boundary members join without a longitudinal gap and extend down to
the scene datum below their terrain-supported visible height, so graded sites
cannot expose a floating lower edge. Review revision v5 adds distinct front-
and side-gate close-ups; revision v6 gives joined west-wall segments one shared
top datum, while revision v7 adds visible gate hardware mounted in the leaf's
terrain-shifted frame. Imported patio-chair, bicycle and pot families now
provide baseline front-lawn obstacles through O8; their CI geometry remains the
lightweight catalog proxy, while imported-catalog review composes the prepared
runtime meshes. Loose front objects are `DYNAMIC_RIGID`, not fixed scenery.

Corrective review revision v8 aligns the complete front boundary, pedestrian
gate and paired driveway-gate leaves on one frontage plane. The driveway's
east leaf terminates at the pedestrian gate's shared west post, and the hedge
starts at its east post, avoiding both duplicate posts and unguarded openings.
The side-passage leaf is a conventional 1.0-by-1.95-m framed door with fixed
infill across the remaining passage width. All at-grade lawn, bed, drive,
entrance-path, front-gate-path and side-passage regions remain neutral planning
boxes only: Genesis binds their semantics and materials to the single native
heightfield and never renders them as raised terrain slabs. Explicit landings,
pavers, steps and edging remain structural or decorative geometry. The seed-0
sedan is inset from the raised stair, and two-window facade patterns retain
balanced corner reveals so neither the vehicle nor window assemblies intersect
the entrance flight.

Revision v9 adds bounded placement dependencies for objects whose ordinary use
requires a nearby support. Each bicycle, patio chair and hose reel declares a
stable `adjacent-support` semantic ID; composition compiles that declaration
into typed `AdjacencyExpectation` evidence, and validation rejects a missing
support or more than 0.25 m standoff. The front bicycle is yawed parallel to
and placed beside the front boundary instead of standing in the lawn route;
rear stored objects use the garden-facing extension as their support. Boundary
height is also seed-variable within physical family ranges: 0.85–1.20 m for
low walls, 1.10–1.65 m for mixed timber fences, 1.25–1.80 m for hedges, and
1.45–1.90 m for side masonry. Joined side segments still share one sampled
height and one terrain-aware top datum. The boundary/gate/vehicle compiler is
isolated in `frontage_layout.py` rather than growing the orchestration module;
route projection also coalesces contained gate hardware into its owning leaf
footprint so decorative detail does not multiply planner obstacles.

Corrective reference-family contract v10: source-anchored frontage profiles
constrain categorical topology before object layout. The qualitative reference
does not fix surveyed dimensions, so lot dimensions, offsets, boundary height,
member spacing and clutter remain seed-variable; it does prevent an observed
raised Dublin terrace from independently rerolling a suburban driveway, opaque
vehicle gate, hedge or timber pedestrian leaf. Dublin raised-basement profiles
now use the Reference 6 family: no in-lot driveway, street-edge parking, low
masonry plinths with iron railings, and a low open-bar iron pedestrian gate.
Tralee wide-gated profiles use the Reference 7 family: a driveway between
rendered boundary walls and piers with paired open-bar metal leaves. Side
passage access stays an independent operable assembly and is represented as a
recessed framed timber door with matching fixed timber infill. Gate roots are
low structural rails and the complete visible leaf is composed from stiles,
rails and bounded vertical bars; this removes the former opaque slab hidden
behind decorative frame members while retaining conservative collidable
members. The visible pedestrian leaf is 1.12–1.34 m in the low Dublin iron
family and the paired Tralee drive leaves are 1.12–1.38 m: they remain lower
than side privacy doors but are not visually buried by the public pavement.
The O5 batch remains unaccepted pending refreshed remote Genesis review and
owner inspection.

The frontage grammar records compatible axes rather than one monolithic gate
template: `boundary-family`, `opening-arrangement`, `gate-leaf-pattern`, and
`pier-family`. Seeded variants within a family change wall and gate height,
railing spacing, leaf-bar count, and plain, graduated, or diagonal-braced iron
construction. Ironwork above a low frontage plinth terminates 0.20 m above the
nominal pedestrian-leaf envelope so it matches the complete visible gate
assembly rather than an internal leaf-height tag; it is a security boundary,
not independently sampled low decorative edging. Timber side doors use boarded
leaves and matching posts/infill. The source anchor constrains incompatible
combinations but does not make successive generated fronts identical.

Vehicle access is fail-closed at the frontage compiler. A topology that names a
driveway must provide at least 0.20 m clearance on each side of the selected
vehicle, and every such driveway compiles exactly two independently hinged
vehicle-gate leaves spanning the complete drive opening. A missing leaf,
undersized opening, or mismatch between topology and layout intent rejects the
scene. O7 neighbour-boundary hedges remain outside both leaves after the PR 180
vegetation integration.

Side-passage leaves now carry the same simulator-neutral motion semantics used
by O4 operable windows rather than an `operable-hinged` appearance tag alone.
Every usable leaf records its resolved west/east hinge, current and maximum
opening angles, complete moving-member assembly, and conservative motion
envelope. Seeded scenes use closed and 78-degree inward-open poses; the leaf,
frame, boards/bars, handle, and hinge straps rotate together while posts and
fixed infill remain static. A blocked party-wall marker is deliberately not
advertised as operable. This contract proves bounded geometry materialization,
not motorization, contact response, or a Genesis revolute-joint controller.

O6 backyard access is explicitly cardinal rather than mandatory. A generated
property owns zero, one, or two structural accesses, never more than one per
house side. Gate protection is independent of that count: dense Dublin
passages are normally represented by operable hinged timber doors, including
two distinct doors when both sides provide access; detached/rural forms may be
open walk-around passages, but may also be gated. Every access has stable
passage, route and optional gate identities. When no structural access exists,
or when none of the recorded access routes is executable for the robot, rear
windows remain physical scene/perception objects but are excluded from the
assigned cleaning task. The robot is not required to reach a backyard that the
site topology makes impossible to enter. A party-wall strip is retained only
as blocked-access evidence and never materialized as a false door.

Rear access is compiled from the actual O3 rear-door anchor rather than a
fixed garden x-coordinate. The door landing bridges its threshold to the
seeded deck or patio, and the deck/patio is centred on that landing so the rear
opening cannot terminate in an unrelated bed or lawn bay. Every O6 customer
garden also closes at the rear lot edge with grounded, seeded-height timber
panels and posts; those members are owned by the site region and remain clear
of the rear structures.

## O6 — Side, Rear And Backyard Objects

Add these 3D objects:

- zero-, one- and two-access side topology with independently gated or open
  passages, turns and protrusions;
- rear patios, decks, mixed ground and split levels;
- rear extension/conservatory access and rear glazing surroundings;
- sheds, greenhouses, pergolas and other bounded outbuildings;
- raised beds, retaining structures and rear boundary walls/fences/hedges;
- clotheslines, compost and storage areas;
- utility cabinets/meters, taps and hose-source anchors; and
- pond/water-feature exclusion geometry or marked regions.

Make them coherent with O1/O2/O5 and the owner-declared backyard checklist.
Every object has an owning/supporting region or attachment. Side/rear routes
include retreat, reverse-only or explicit no-turnaround behavior where needed.
Task truth omits rear-window work whenever every structural rear route is
unexecutable.

Batch-specific acceptance:

- [-] Actual side-access, backyard, rear-facade, robot-height and overhead views
  make access, levels, structures, utilities and exclusions inspectable.
- [-] Full bounds, support/contact, float/embedment and clearance evidence apply
  to every placed object.
- [-] Nominal rear access remains executable; deliberate narrow, blocked,
  split-level and no-valid-base cases have stable outcomes and recovery truth.
- [-] Front/side/rear region counts, shapes, adjacency, nesting, elevation,
  material, connection and object contents vary physically rather than by tag.
- [-] New coherent arrangements of already supported regions and objects require
  seeded grammar/configuration changes, not a new whole-garden template or
  semantic-kind-specific placement code.

Implementation handoff (2026-07-17): the same branch implements seeded side
passage outcomes, deck/patio assemblies, sheds, greenhouses, pergolas, raised
beds, clotheslines, storage/compost, utilities, water-source anchors and a
protected water no-go envelope. `just render-m8-o6-backyard-access` writes its
manifest to
`artifacts/milestone-8/o6-backyard-access/o6-runtime-review-manifest.json`;
the inspected seed-2 portfolio maps 425 collision-disabled kinematic visual
entities across side-access, backyard, rear-facade, robot-height and overhead
views. Internal visual QA passed those views, including the deliberately
narrowed side passage. O6 remains **Not accepted** pending independent review,
and the visual evidence carries the same explicit physics/navigation claim
boundary. Access contract `m8-o5-o6-access-v8` additionally sweeps the complete
rear-access and retreat centerline against stay/no-go boundaries, combines that
result with the physical side-passage clearance, and emits a stable blocked
outcome when either envelope is invalid.

Party-wall topologies segment the east customer boundary around the actual
house bounds. Front and rear runs stop before the facade instead of rendering a
continuous wall through an attached or slightly lot-overhanging shell; the
blocked access marker remains inside the measured customer strip.

## O7 — Vegetation Objects

Add these 3D objects:

- mature and young tree trunks;
- task-relevant branches and canopy volumes/meshes;
- root-area exclusions and optional local root-driven terrain relief;
- shrubs, topiary and low vegetation;
- hedges as recognisable vegetation rather than opaque wall labels; and
- plants and pots/planters not already delivered in O5.

Make them coherent with O1/O5/O6 support regions, boundaries, routes, mast
clearance, occlusion and protected-property semantics. Use decimated visual
geometry and collision only where the task interaction region requires it.

Batch-specific acceptance:

- [-] Runtime 3D renders show grounded trunks, plausible crown scale, readable
  hedges/shrubs and non-repetitive placement in integrated front and rear sites.
- [-] Trunks, branches/canopy and roots have distinct task semantics and do not
  float, intersect buildings unintentionally or silently block nominal access.
- [-] At least one root/branch case changes support, route, base-pose or mast
  clearance evidence.
- [-] Distant vegetation renders without collision; reachable vegetation retains
  the required collision/protected-object behavior.

Implementation handoff (2026-07-18): branch
`feature/m8-o7-vegetation-completion` implements deterministic mature, young
and contextual tree assemblies with separately selectable root, trunk, branch
and canopy semantics, generated low-poly meshes, grounded aggregate placement,
plant/planter integration and a seed-3 front-root route effect. Distant context
vegetation is proven outside the task-interaction envelope and remains
visual-only; reachable members retain their simulator-neutral protected/static
roles. `just render-m8-o7-vegetation` regenerates the exact Genesis review at
`artifacts/milestone-8/o7-vegetation/`: 49 isolated-model artifacts across
eight canonical views and 13 integrated-site artifacts, with shaded,
semantic-ID, collision-role, normal, edge and world-bounds passes. Internal
visual QA inspected the post-debloat outputs and found the assemblies grounded,
connected and materially coherent. O7 remains **Not accepted** pending
independent review; the manifests explicitly mark collision/contact, support,
dynamics, navigation and policy outcomes as not evaluated.

Imported-bush follow-up (2026-07-18): branch `feature/m8-proper-bushes`
replaces O7's shrub/hedge review appearance with pinned CC0 imported foliage:
two dense round bush variants from Yughues' OpenGameArt `Free Hedges` pack and
one Poly Haven `shrub_04` vine variant. Reachable shrub/hedge semantics export
separate conservative box proxies, imported foliage remains collision-free,
two grounded hedge-fence runs follow the customer/neighbour boundary, selected
low walls receive attached hedge caps, and the east wall owns collision for two
visual vine patches. See
[`m8-o7-imported-bushes.md`](./m8-o7-imported-bushes.md) for source hashes,
budgets, claim boundaries, and reproduction. This follow-up does not change the
independent acceptance state; elastic/deformation behavior remains
**Not evaluated**.

## O8 — Vehicles And Ordinary Imported Assets

Add these 3D runtime assets:

- cars (vans are optional development fixtures);
- bicycles;
- shovels, tyres and garden tools;
- benches, tables and garden furniture;
- toys, pots and small clutter;
- hoses, cables and reels; and
- representative storage/debris objects needed by the fixed sites.

Make them coherent with O1/O5/O6/O7 surfaces, routes, stabilizer zones, mast
workspace and protected-object truth. Implement only the shared acquisition,
normalization, decimation, catalog, provenance, bounds and collision plumbing
needed to add these assets without per-kind runtime code.

Batch-specific acceptance:

- [-] Every asset is licensed/provenanced, normalized to metres, aggressively
  decimated, hash-pinned and inspected as the same runtime GLB loaded by Genesis.
- [ ] Every visible source/runtime asset is realistically proportioned and
  materially coherent after decimation. Kenney, Quaternius and comparable
  stylized/toy-like packs are absent from the M8 catalog and every generated,
  fixed, `ci_fast`, `review`, `perception_eval` and `ENV-012` scene; any isolated
  `debug_fixture_only` asset is mechanically unselectable by those paths.
- [-] Reachable/protected assets render and collide through the runtime mesh or
  a measured bounded proxy; outside-context assets have no collision state.
- [ ] Scale, grounding, material/UV, collision fit and recognition pass both
  isolated actual-3D review and at least one integrated site review.
- [-] Nearby-car, bicycle, dense-clutter, hose-route and movable-object cases change
  clearance/task outcomes without making every nominal route invalid.
- [-] Decision 0005 triangle/texture budgets and immutable R2 asset-lock
  requirements pass; missing reviewed family manifests remain explicit.

Corrective implementation note (2026-07-18): the project-authored 15-family
catalog is retained only as lightweight CI, pipeline-diagnostic and
explicitly labelled synthetic-training fixture data. It is not an O8 visual
candidate. Catalog entries now carry an origin and every consumer names an
explicit profile: `CI_FIXTURE`, `QUICK_PIPELINE_REVIEW`, and
`SYNTHETIC_TRAINING` may select local fixtures, while `M8_RUNTIME`, `M8_REVIEW`,
`PERCEPTION_EVAL`, and `ENV_012` fail closed unless every selected entry is an
imported, hash-pinned CC0 asset. `just render-m8-o8-local-fixtures` regenerates
the former portfolio with an explicit non-acceptance claim boundary. O8 remains
**Not accepted** while the accepted imported review portfolio, accepted
immutable distribution-lock consumption, dynamics evidence and independent
review are pending.

Scope decision (2026-07-21): van and wheelie-bin are optional P0 development
families. Accepted selectors require and load the 13 imported CC0 families and
ignore those two local fixtures, so they no longer block `M8_REVIEW`,
`M8_RUNTIME`, `PERCEPTION_EVAL`, or `ENV_012`. Generated occupied scenes use the
imported patio-chair family in place of wheelie-bin. The optional fixtures do
not count as accepted visual, diversity, dynamics, or qualification evidence.

Distribution progress (2026-07-18):
`config/assets/locks/m8-o8-development-v1.json` now binds the complete current
development catalog to 84 immutable R2 objects. The portable closure contains
the 15 catalog manifests, their runtime manifests, GLBs, USD layers and textures
with per-family provenance. A cold consumer materialized it after the producer
tree was moved away, a second invocation downloaded zero objects, and the
lock-backed Genesis kinematic review render completed. This proves prepared-mesh
reuse and the distribution/render plumbing only. Accepted selectors now ignore
the optional van and wheelie-bin fixtures in that closure and select the 13
imported families; the historical render is still not visual or physics
acceptance evidence.

Acquisition progress (2026-07-18): the curated Poly Haven preparation manifest
covers twelve of the thirteen acceptance-selected ordinary families. The Shed
collection is a coherent
backyard source for garden tools, furniture and small clutter; other Poly Haven
collections are used when their object identity is a better match. The pinned
CC0 BlenderKit bicycle supplies the thirteenth imported family. Van and
wheelie-bin remain optional development fixtures. Poly Haven's realistically
proportioned `covered_car` supplies the first sedan-family obstacle; its cover
makes it a valid stored/parked-car variant rather than the eventual complete
sedan variation set. Development preparation may overlay the optional local
fixtures, while accepted profiles ignore them and fail closed on any of the 13
selected imported families. General
props are capped at `900` runtime triangles. The topologically simple tiny ball,
planter-pot and glove families use the stronger `300`-triangle, `128 px` tier.
Fewer than twenty percent of the thirteen accepted families may use a measured
complex/large-mesh exception of at most `1,500` triangles; the bicycle is the
first such exception after the `900`-face attempt failed visual recognition and
its thin material regions reached their topology floor. The prepared GLB count,
not Blender's transient edit-mesh count, enforces the ceiling.
Verified upstream download bundles are retained in an ignored,
provider-scoped review cache after the derived runtime GLB, USD layer and
acquisition lock are complete. The lock names that cache, and deletion requires
explicit reviewer approval of the corresponding simplified meshes. A failed
preparation likewise retains its scoped temporary workspace for another pass.

The curated BlenderKit overlay pins a CC0 city bicycle by public asset/version
identifier, file identifier, byte size and SHA-256. `just
prepare-m8-o8-imported-catalog` reads `BLENDKIT_API_KEY` only from the process or
an ignored env file and invokes a separately installed Blender executable for
headless `.blend` to GLB conversion. Blender is not a project or CI Python
dependency. The lock records the Blender version but never the credential or
temporary signed URL; successful preparation retains both `.blend` and
converted source GLB in the ignored review cache until the decimated mesh is
explicitly approved. Van and wheelie-bin are not external-source gaps after the
2026-07-21 P0 scope decision because accepted selectors do not select them.

Loose lightweight families are `DYNAMIC_RIGID`, not fixed decoration. The
bicycle, optional development wheelie bin, shovel, tyre, patio chair, toy ball,
storage crate,
watering can, planter pot and garden gloves therefore remain physically
pushable inside the interaction region. Furniture and mounted objects remain
static colliders. Their Genesis stage instances start above neutral support by
the greater of `0.005 m` or one percent of prepared asset height, avoiding
zero-clearance collision-mesh initialization without changing neutral
task-clearance geometry or lifting static objects. O8 is still **Not accepted**
pending accepted imported isolated/integrated renders,
Genesis dynamics evidence, accepted-pack publication and independent review.

Professional-surface implementation progress (2026-07-18): a separately
hash-pinned Poly Haven CC0 catalog now covers nineteen architectural and terrain
material families with 1K diffuse, roughness, OpenGL-normal and displacement
channels. The opt-in material pass reuses the existing O2 Genesis review scene;
it does not introduce another scene, camera portfolio or physics path. Visual
boxes retain their exact compiled transforms and dimensions but materialize as
non-colliding six-face metric-UV meshes that share the prepared source textures,
so every face uses a documented metre-scale tiling. Source capture dimensions
remain immutable provenance; a bounded visual-scale multiplier calibrates wall
finishes whose source repeat is too dense at whole-facade scale. Genesis 1.2.2
has no displacement surface input, so bounded catalogued height amplitudes
strengthen the visual normal only. Seeded weighted selection independently
samples brick, roughcast, smooth render, clean painted plaster, or weathered
painted masonry for customer and adjoining houses. Collision, support,
cleanability and task truth remain unchanged. Seeded opening semantics select
one plausible rear/side bathroom aperture and usually obscure both its panes
and exterior-door glazing with a milkier semi-transparent review surface.
Those panes remain `GLASS`; the privacy treatment changes neither reachability
nor cleaning truth. This is implementation progress, not O1/O2/O8 acceptance;
the generated portfolio still requires independent visual review.

## BG-1 — Interior Background Dressing Behind Transparent Glazing

Add actual runtime 3D basic rooms behind transparent exterior glazing so the
cleaning-head, robot-height, facade, and oblique cameras do not see an empty
shell or unrelated exterior context through ordinary house windows. The
bounded minimum comprises seeded curtains; level-aware floors, ceilings, and
room closures; hanging lamps; and basic furniture and plants.

The detailed contract is the
[M8 interior-background task](./m8-interior-background-dressing.md). It is not
an additional object batch and does not add indoor navigation or task truth.
All members remain `KINEMATIC_VISUAL`, collision-disabled context, while pane
cleanability, routes, target denominators, and expected task outcomes remain
owned by their exterior contracts.

Implementation progress (2026-07-18): revision
`m8-interior-background-v1` is integrated with the current level-aware house
model, including raised-basement level elevations. Room closures clear the
current 300 mm facade envelope; curtains and radiators clear sills, frames, and
wall members; bathroom privacy glazing does not receive a conflicting curtain.
OpenUSD preserves the visual-only roles, and the Genesis review manifest checks
exact `KinematicEntity` materialization and records the inventory and runtime
costs. Controlled actual-Genesis render evidence and independent visual review
remain open, so BG-1 and all object-batch acceptance states remain unchanged.

## O9 — Neighbourhood And External Context Objects

The qualitative coverage basis is the owner-supplied
[Dublin residential street](../../research/procedural-environments/dublin-residential-streets/README.md)
and [Tralee residential street](../../research/procedural-environments/tralee-residential-streets/README.md)
reference sets. O9 implements their recurring, composable street-section,
neighbourhood, vegetation, parking, utility and distant-context axes; it does
not reconstruct a photographed street or infer dimensions and ownership from
the screenshots.

The first implementation slice is `p0-residential-grammar-v9`. It adds eight
mostly-fixed review profiles; each retains one source reference and permits
only profile-compatible variation through stable per-property child seeds.
Profiles and their primary reviewed axes are:

| Profile | Source anchor | Primary street axes |
| --- | --- | --- |
| `dublin-street-close` | `dublin-street-02` | inward-facing close, mature verge trees |
| `dublin-bus-corridor` | `dublin-street-04` | marked distributor road, utilities |
| `dublin-inner-urban-terrace` | `dublin-street-07` | tight terrace frontage, overhead wires |
| `dublin-public-green-edge` | `dublin-street-09` | housing opposite an open green |
| `tralee-estate-court` | `tralee-street-02` | estate court and traffic calming |
| `tralee-curved-green-edge` | `tralee-street-07` | curved continuation and open green |
| `tralee-bungalow-estate` | `tralee-street-06` | wide bungalow plots and raised table |
| `tralee-mature-tree-avenue` | `tralee-street-10` | mature tree avenue beside public green |

### O9 Production Neighbourhood Contract

An O9 production scene uses one bounded row topology, rather than recursively
generating an unbounded neighbourhood:

- the customer-property side contains five independently seeded neighbour
  properties to the left and five independently seeded neighbour properties to
  the right;
- the opposite side contains either one bounded public lawn/green or one more
  independently seeded house row, as selected by the reviewed street profile;
- the street assembly continues the road, kerbs, verges and footpaths through
  the complete bounded context, then adds the profile-selected markings,
  traffic calming, parked context, drainage, trees, lights and utilities; and
- no context property recursively emits another neighbourhood.

Each neighbour property derives a stable child seed from the scene seed and its
semantic property ID. That child seed is passed through the existing exterior
residential grammar and controls the profile-bounded house form, dimensions,
facade/material assignment, roof, window/door rhythm, porch/bay treatment and
simplified lot treatment. Context generation must not introduce a separate
neighbourhood-wide house-style sampler or translate one identical house model
across the row. A Dublin terrace-compatible row cannot sample an unrelated
Tralee bungalow, and a bungalow row remains bungalow-compatible.

Context is a deliberate LOD of an existing seeded residential property. Retain
the recognisable exterior house, a simple lot/drive/boundary treatment and only
the vegetation or parked occupancy needed by the street profile. Exclude
interiors, cleaning/task detail, dense grass instances, detailed backyard
clutter and other active-property contents that do not materially change the
street view. All retained panes become non-target context glazing and all
retained objects are neighbour-owned `KINEMATIC_VISUAL` geometry.

Every row uses one shared ground datum: houses are positioned on the same lane
elevation even when the active customer property has local terrain detail. Each
profile also owns one lane-compatible height family. Deterministically 70--90%
of houses in a row use the canonical height/form band; the bounded remainder
may use a compatible height variant. Variation may change the building height,
but it must not create arbitrary per-house ground offsets or incoherent storey
families.

Seeds select only reviewed variation that exists. Geometry and semantic
material variation already present in the residential grammar may be reused.
Photographic texture variation requires a small reviewed shared texture
catalog; seeds select and transform catalog entries but never allocate or load
one unique texture asset per house. If only one reviewed texture exists, the
manifest must not claim that a new seed created another texture.

Every object contributed by this slice is neutral
`KINEMATIC_VISUAL` context owned by `public` or `neighbour`; context glazing is
explicitly non-target glazing and context vehicles are excluded from task
dynamic-change selection. The validator classifies context using complete
world bounds, including oriented geometry: touching or crossing the current
task envelope fails closed. The collision-enabled Genesis materializer compiles
supported visual context geometry into one disconnected mesh aggregate with
`gs.materials.Kinematic()` and `collision=False`, while physical site objects
remain on their existing rigid path. Material-sensitive review rendering uses
a bounded number of material-grouped aggregates rather than one entity and
mesh parse per semantic object. These implementation facts and the accepted
tier comparison do not accept O9: actual-3D review, complete
runtime-type/solver evidence, mutation evidence, ray behavior and final
independent review remain open below.

Development evidence for this slice (not acceptance evidence):

- remote focused O9 contract coverage after the primary-shell visual
  remediation: `19 passed in 17.66s`;
- remote legacy procedural/topology regression coverage: `53 passed in
  111.26s`;
- remote exact Genesis aggregation/type and mesh-preservation coverage: `2
  passed in 21.72s`; the O9 semantic context shared one exact
  `KinematicEntity` and `KinematicSolver` aggregate;
- remote post-opacity regression coverage: `18 passed in 16.34s`, followed by
  `4 passed in 30.88s` for the rebased aggregation, textured-film,
  non-target-glazing appearance and exact-Genesis materialization nodes; and
- forced-remote render dispatch job `20260718T192304Z-f546ba10` produced the
  seed-811 `dublin-street-close` development overview, central street close-up
  and valid manifest with `1,951` semantic objects. The post-review remediation
  excludes the active-property grammar's bounded adjoining-house preview from
  every independently generated context property, retains simplified front
  frames and sills around non-target glazing, uses muted blue-grey review
  glazing without changing its `GLASS` material truth, and reduces the nearest
  active-to-context center intervals to `13.25--14.15 m`. The overview and
  close-up are development composition checks, not the multi-view independently
  reviewed actual-3D evidence required to accept O9; and
- local EGL render-dispatch record `20260722T012357Z-c94aa6ff` executed the
  schema-v3/runtime-v2 tiered and counterfactual all-rigid modes in fresh
  processes on the same identified host. Both modes retained the same 59
  geometry-batched runtime entities, semantic-ID digest
  `df259b701bd4d8a0582a31d612df86f041f71d83c579671fc48b01d84edfa180`,
  task-relevant outcome and zero faults. Tiered context contributed zero rigid
  semantics and 1,645 kinematic semantics; the counterfactual contributed 1,645
  rigid semantics and zero kinematic semantics. The accepted comparison
  (`dff1b3cc65e9d07dcca237f38b8c1cf5647c65a91384b73b14405dfd1fd985d2`)
  records a `0.9337` p95-step ratio. Build, reset, median-step, offscreen-render
  and peak-RSS ratios remain recorded and were not claimed as improvements.

Add these 3D objects:

- west/east adjacent lots and houses with coherent frontages;
- rear or surrounding houses and extensions where visible;
- continued road, footpath, verge, kerb, drive and boundary segments;
- parked context vehicles and street vegetation;
- utility poles/wires, streetlights, signs, drains and ordinary street
  furniture; and
- bounded distant context needed for credible occlusion and scene exits.

Make them coherent with the O1 street and O2-O8 active property. Compile the 3D
task interaction region from every normal/fault/recovery robot and task envelope.
Context wholly outside it is visual-only; touching/inside objects are collidable
or dynamic. Seeded visual motion uses simulation time and stays outside the
region for its complete trajectory. The Genesis adapter must materialize every
visual-only object before scene build through `gs.materials.Kinematic()` as a
kinematic-solver-owned `KinematicEntity`, never as a fixed or
collision-disabled `RigidEntity`.

Batch-specific acceptance:

- [-] Actual overview, street, active-property and semantic/collision views make
  the neighbourhood coherent and distinguish customer, public and neighbour
  ownership.
- [ ] Distant context uses reviewed realistic-source LODs, impostors or
  billboards; distance and kinematic materialization never permit a stylized
  asset pack to enter accepted M8 imagery.
- [-] Visual-only Genesis entities retain render/semantic identity and add no
  collision, contact, constraint or rigid state; runtime type/solver evidence
  proves they are not `RigidEntity` objects, and ray behavior is recorded.
- [-] A mutation that replaces a visual-only `KinematicEntity` with a fixed,
  collision-disabled `RigidEntity` fails even when rendered pixels match.
- [-] Objects just outside, touching, inside and crossing each interaction
  envelope are classified, rejected or promoted correctly.
- [x] Equivalent all-rigid and tiered scenes preserve task-relevant outcomes and
  demonstrate measured build/compile/step/render/memory improvement; the tiered
  report proves external context contributes zero rigid-solver entities or
  geometries.
- [ ] Fixed gate/door, vehicle/movable-object and vegetation/clutter events use simulation
  time and produce deterministic evidence invalidation and recovery outcomes.
- [-] Fixed Dublin and Tralee neighbourhood profiles collectively realize the
  required street-reference axes, and every reference checklist item maps to a
  compiled capability, deterministic test and independently reviewed actual-3D
  artifact or to an approved scope decision.

## Incremental Visual Quality

Every object batch includes appropriate low-resolution runtime materials and
lighting sufficient to judge that batch. `ci_fast`, `review`, and
`perception_eval` profiles evolve incrementally; a final rendering batch is
forbidden because it would permit unusable geometry to accumulate unseen.

By `O9`, integrated sites must include coherent facade, roof, frame, glass,
hard/loose/soft ground, vegetation, vehicle, metal, timber, plastic and clutter
surfaces; deterministic lighting/weathering choices; actual 3D diagnostic
passes; and numeric triangle, texture, entity, build, step, render and memory
budgets. A render-profile or LOD change cannot change semantic IDs, collision,
cleanability or task truth.

## One-Thousand-Environment Synthesis Corpus

After `O1`-`O9`, the generator must demonstrate breadth rather than only a fixed
portfolio. `just synthesize-m8-environments count=1000 output_dir=<path>` owns
the `ENV-012` corpus.

The [Genesis corpus-capture task](./m8-genesis-corpus-capture.md) implements an
actual-rasterizer, kinematic visual pre-capture of aligned RGB, depth, semantic
class, and normal channels plus exact failure accounting. It is useful M9 data
source infrastructure but remains `IMPLEMENTED_UNACCEPTED`: grouped visual-only
entities and a fixed site camera do not satisfy the full per-scene
materialization, robot reset/step, stable instance mapping, physics, visual
sample review, or M8-FINAL requirements below.

`just render-dispatch render-m8-final-qualification-corpus ...` is the separate
full qualification executor. For every exact neutral unit it compiles the
non-flat terrain, audits the post-compilation task oracle, renders a low-
resolution lot-local O1--O9 overview with the locked texture/vegetation/asset
catalogs, publishes an O1--O6 ENVF-1 bundle, loads the rigid robot through
LOAD-1, resets at the qualified default spawn, drives every authored executable
O5/O6 route and safe retreat through runtime authority, checks stable semantic
mapping and one-native-terrain parity, records measured costs, and enforces the
checked-in qualification budget. Every result remains in its
original ordinal as either complete evidence or a stage-specific failure. A
development-prefix run remains explicitly incomplete; only the full 1,000-unit
report can pass.

The same command writes the corpus-wide categorical, compatible-pair,
continuous-bin, terrain, and abnormal-soiling report plus the deterministic
review selection. The selection contains declared fixed Dublin, Tralee and rear
profiles, at least two members per required bucket, all measured extrema and
performance outliers, and deterministic fill to 100; it is not itself a human
review record.

### Registered inputs and failure accounting

- The ordered 1,000 seeds and generator, capability, asset, material, renderer,
  Genesis, terrain, robot-geometry and task revisions are committed before the
  run.
- The command consumes each seed exactly once. It cannot replace, retry,
  regenerate until valid, filter, or relabel a failed seed.
- Any generation, validation, Genesis build/reset/step, render, digest,
  diversity, coverage or budget failure makes the corpus fail and remains in
  the report.
- The corpus is development/synthesis evidence and is disjoint from the
  `ENV-011` validation, future-qualification and challenge populations.

### Material-distinctness signature

Each environment has a versioned structural-diversity signature derived from:

- settlement form, house sharing/storeys/roof/extensions, lot topology and
  quantized dimensions/placement;
- window opening shapes, member/pane graphs, projections, operating states,
  decorative physical classes and target-height composition;
- front/side/rear region containment and adjacency, surface/elevation layout,
  access connections, structures and exclusions;
- terrain family plus quantized grade, relief, support-risk and structural-join
  composition;
- vegetation and imported-asset categories, counts and quantized placement
  relative to their owning support/task regions;
- neighbourhood lot/building/street/context topology and interaction roles; and
- task-oracle spawn/default, route, base/approach, target, water and
  expected-outcome structure.

The signature excludes the seed itself, semantic-ID spelling, object ordering,
camera choices, colour, texture variant, lighting/weather, and differences below
the versioned geometry quantization thresholds. Thresholds must be justified
against robot/task dimensions and cannot be smaller than `0.10 m` horizontally,
`0.02 m` vertically, or `2 degrees` merely to manufacture uniqueness.

All 1,000 signatures must be unique. Exact scene-manifest uniqueness is also
required but cannot substitute for structural-signature uniqueness.

Current neutral-stage evidence (2026-07-21): the exact first 1,000 registered
entries were consumed once by
`just synthesize-m8-neutral-corpus 1000 artifacts/milestone-8/dynamic-neutral-v12-1000-r1`.
It produced 1,000 valid manifests and 1,000 distinct structural signatures with
no replacement, retry or filtering; all checked neutral stratum minima passed,
including 273 geometrically solvable dynamic-site changes.
The data-source catalog binds report digest
`f336ba31553b626bbf5925e1e812b51e089d6c0a3d52261dc451308462036979`.
This is one neutral generation pass only: it does not claim Genesis execution,
visual review, second-run determinism, complete axis coverage or M8 acceptance.

### Distribution and coverage

- Terrace, semi-detached, detached and bungalow families each appear in at
  least 200 environments.
- Front-, side- and rear-work configurations each appear in at least 200
  environments; a scene may contribute to more than one stratum.
- Every mandatory `ENV-011` terrain, access, target-height, water and dynamic
  stratum appears in at least 100 environments in this synthesis corpus.
- At least 600 environments have a materialized positive house-to-road macro
  grade of at least `1 degree`. At least 100 environments occupy each of the
  `1-5 degree`, greater-than-`5`-through-`15-degree`, and
  greater-than-`15`-through-`30-degree` bands, including at least 20 in the
  `27-30 degree` near-maximum band. Counts derive from the materialized
  house/road datums and geometry, not requested profile tags.
- Every above-`15-degree` site declares whether continuous slope, steps,
  terraces, retaining structures, or their composition realizes the elevation
  change and records the resulting spawn, route/retreat, support, cleaning-base,
  skip and manual outcome.
- Every supported categorical value owned by `O1`-`O9` appears in at least 20
  environments unless a stricter minimum above applies.
- Every declared compatible pair of categorical values appears in at least five
  environments. Missing pairs require an explicit capability incompatibility,
  not an omitted generation path.
- Every continuous generation axis occupies at least 10 declared task-relevant
  bins with at least 20 environments per bin. Axes with a smaller physically
  meaningful domain declare and justify fewer bins before generation.
- No structural-diversity signature bucket may be manufactured solely by
  changing non-task visual variation or sub-threshold geometry.

### Runtime and visual evidence

- All 1,000 scenes compile and pass complete geometry/task validation.
- Every manifest contains exactly one canonical scene-wide height-map digest;
  every runtime contains exactly one matching native Genesis `Terrain` entity
  and no supporting ground plane, box, or per-region terrain body.
- All 1,000 materialize, reset at their qualified deterministic default spawn,
  and step in Genesis while retaining stable semantic entity mapping.
- Every scene writes at least one low-resolution actual-3D Genesis overview plus
  its camera, renderer, runtime-geometry and artifact digests.
- The command records per-scene and aggregate build, reset, step, render,
  memory, entity, triangle and texture costs and enforces checked-in budgets.
- Visual inspection uses a deterministic sample of at least 100 environments.
  It includes at least two examples from every declared coverage bucket, all
  fixed Dublin/Tralee/backyard/business scenes, every structural or performance
  extremum, and every detected outlier. The remaining renders remain indexed
  and inspectable; they are not falsely marked manually reviewed.

### Acceptance

- [-] Exactly 1,000 registered seeds produce exactly 1,000 valid scene
  manifests, Genesis runs and actual-3D overview renders with no hidden retry,
  replacement or filtering.
- [-] All 1,000 satisfy `ENV-013`, including the one-map/one-entity count,
  bounded centre-biased house offset, surface-specific relief, join and support-
  authority mutation tests.
- [-] Exactly 1,000 unique structural-diversity signatures pass the exclusion
  and quantization rules above.
- [-] Settlement, work-region, mandatory-stratum, categorical, compatible-pair
  and continuous-axis coverage minima all pass.
- [ ] The deterministic visual sample contains at least 100 environments and
  closes every required bucket/extremum/outlier review without pretending to
  review uninspected renders.
- [-] Two identical executions produce byte-identical neutral manifests,
  signatures and coverage reports; Genesis images/numerics satisfy recorded
  tolerances.
- [-] The complete synthesis command and `just check` pass.

## M8-FINAL — Final M8 Qualification Gate

After `O1`-`O9` and the 1,000-environment synthesis corpus are accepted,
`just evaluate-procedural-environments` regenerates, validates, materializes,
renders and summarizes the complete suite. This gate adds no new 3D object
family. If it reveals a missing or incoherent object, work returns to that
object's owning batch.

The development command `just render-dispatch render-m8-final-scene ...`
materializes the current locked PBR and O8 catalogs, the pinned O7 foliage
catalog, and one explicitly non-level O1 heightfield before composing the
complete O1-O9 OpenUSD stage into one visual-only Genesis scene. Its canonical
portfolio is deliberately lot-local: entry, front-garden, facade,
cleaning-head-distance, both side-access, rear-garden, backyard, rear-facade
and frontage-grade cameras remain below `4 m` and inside the robot-relevant
site envelope. O9 remains materialized as realistic surrounding context but
does not justify aerial or distant-neighbourhood training views. The manifest
fails on a zero-grade or zero-relief terrain and records one native terrain,
PBR/asset provenance, camera poses, runtime mappings, timings and image
digests. The same render now also writes, for every lot-local view, calibrated
RGB/depth policy-candidate payloads and stable uncolorized semantic/normal
arrays beneath a physically separate `training-truth` path. These static frame
bundles replace neither the controller-backed episode recorder nor acceptance.
`just render-dispatch render-m8-final-corpus ...` applies this same O1--O9
materializer and shared asset locks to an exact ordered neutral prefix, writes
one 11-view bundle per successful unit, and retains every requested unit as a
success or explicit failure without replacement or filtering. Because neutral
manifests intentionally retain a flat placeholder height array, this bridge
invokes the shipped deterministic terrain compiler from each unit's exact
seed/profile/frontage-grade identity before enforcing non-zero relief; it keeps
the original neutral manifest digest as source provenance.
`just render-dispatch render-dqa-source-batch ...` is the scalable dataset-only
entry point over the same materializer. Its default shard requests seeds `0-9`
and ten lot-local RGB frames per seed, for 100 training-source images in total;
depth, stable semantic IDs, normals, camera calibration, scene identity, and
digests remain adjacent sidecars rather than additional RGB examples.
`seed_count`, `images_per_seed`, and deterministic whole-seed sharding are
explicit command axes. Increasing `images_per_seed` keeps all calibrated views
from one immutable scene under one `reconstruction_group_id`, and sharding never
splits that group across workers. The command materializes visual geometry and
non-flat exact terrain without requiring a qualified rigid spawn, controller
reset, or motion; every requested sample remains either one capture or one
recorded failure without retry or replacement. These outputs are source data
for later `DATA-1`, `DQA-13`, and `DQA-14` work, not evidence that their label,
diversity, split, reconstruction, or model-quality gates pass.
Development renders explicitly select `QUICK_PIPELINE_REVIEW` and remain
blocked from final acceptance. The qualification executor instead selects
`M8_REVIEW`; it accepts only a complete imported/provenance-valid catalog and
cannot silently fall back to project fixtures. The currently checked-in
development lock therefore fails that qualification boundary until a reviewed
acceptance lock is supplied.

`just reserve-m8-populations` consumes the checked-in outcome-independent
ENV-011 population plan and writes immutable scene manifests, task-truth
digests, structural fingerprints, mandatory and abnormal-soiling strata, exact
generation failures, the sealed split catalog, and its audit. The catalog
validator rejects cross-split exact or structural near-duplicates, unsealed or
outcome-selected reservations, insufficient completion-eligible counts, and
missing per-stratum/clean-control/abnormal-soiling coverage.

`just evaluate-procedural-environments` no longer manufactures a one-scene PASS
for four placeholder suites. It now reads the content-addressed neutral,
execution, coverage, review-selection, independent-review, and population
artifacts and fails closed on missing files, malformed/stale digests, incomplete
denominators, budget/runtime failures, review gaps, task-oracle gaps, or split
overlap. This implements the final orchestration contract but does not accept M8
until the full corpus, reservations, and fresh independent reviews exist.
`just render-dispatch render-m8-final-qualification ...` executes every
machine-owned stage in order and always writes a preparation/evaluation result.
`just close-m8-visual-review ...` is the only closure path: it consumes an
independently authored decision for every selected unit and binds those
decisions to the exact selection and render-manifest digests. It does not infer
approval from successful rendering.

The coverage contract now rejects newly observed but undeclared topology,
terrain, water, or soiling values and undeclared continuous measurements. It
also fixes terrain-case accounting to retain one complete bucket ID rather than
accidentally splitting the ID into characters. Lot width uses ten bins; the
four-choice lot-depth and setback axes carry checked-in reduced-domain
justifications.
The checked-in specification also names the exact 12 business handoff units.
It is copied into qualification evidence and digest-bound to the report; the
final evaluator independently recomputes coverage and review selection instead
of trusting their internally consistent claims.

The gate requires:

- [-] The complete `ENV-012` 1,000-environment synthesis corpus passes and its
  corpus digest is recorded without overlapping any `ENV-011` population.
- [-] Every accepted scene owns an immutable task oracle with qualified spawn
  candidates, one deterministic default spawn, safe completion pose, target
  panes, routes and base/approach poses, support/stability/mast evidence,
  protected objects, water mode, expected outcomes and metric denominators.
- [-] Every spawn has a stable ID; `T_site_chassis` XYZ metres and normalized
  XYZW quaternion; a bound robot-description revision; zero initial
  linear/angular base velocity; and stable-actuator-ID-keyed initial
  mast/joint/stabilizer values in declared SI units plus operating mode.
  Complete reset-state geometry has no unintended penetration/contact, has
  valid intended support contacts, is stable, is inside the task region/site
  boundary, and is connected to the profile-required route or retreat; mutation
  tests reject every violation with structured reasons.
- [ ] O5+ qualification scenes execute their declared approach route and safe
  retreat with the represented robot in Genesis. Reset/settle, one simulation
  step and simulator-neutral geometric preflight do not satisfy this gate.
- [ ] Authored gate/door, vehicle/movable-object and vegetation/clutter changes are applied
  at their declared simulation times and produce deterministic observation or
  evidence invalidation, replanning and safe recovery outcomes.
- [x] Equivalent O9 all-rigid and tiered-context scenes preserve task-relevant
  outcomes while the measured build, compile, step, render and peak-memory
  report proves the tiered path's benefit and zero external-context rigid-solver
  participation.
- [x] The bounded Genesis soft-ground decision experiment compares the rigid
  `Terrain` baseline with a supported localized MPM/FEM/PBD composition across
  coupling, support/stability outcome, determinism and cost, then records either
  adoption or an approved rigid-terrain limitation without custom ground
  physics.
- [-] Nominal jobs contain at least two target windows, four cleanable panes,
  two justified bases/approaches, a complete in-region route and multiple target
  height bands except declared bungalows.
- [-] The corpus contains declared, seeded abnormal-soiling coverage across
  multiple severity bands, pane sizes/heights, window families, lighting and
  viewpoints, with localized adhered-contamination cases and clean controls;
  the synthesis report counts materially rendered variants rather than tags.
- [-] Validation, future-qualification and challenge reservations preserve
  disjoint abnormal-soiling cases and their pane-local truth so M9 and later
  completion/supervision evaluation can measure missed/false reclean requests,
  box localization, repeat count and extra-scrub intent without policy access
  to evaluator labels.
- [-] At least 12 immutable business handoff scenes collectively cover every
  named house, window, garden, terrain, access, vegetation, asset,
  neighbourhood, water and occupied-site family.
- [-] Every Dublin and Tralee frontage/street, backyard, window, terrain and
  rendering checklist item links to a capability, test, integrated actual-3D
  artifact and scene ID, or an approved scope decision.
- [-] Validation and future-qualification reservations meet `ENV-011`; model or
  policy results did not select, remove or relabel manifests.
- [-] Coverage derives from compiled geometry, relationships, materials, task
  truth, Genesis observations and current asset reviews, never requested tags.
- [-] Every accepted scene has a valid generated OpenUSD stage and sidecar;
  neutral-to-USD-to-Genesis identity, transform, geometry/material, visibility,
  and collision-role parity passes; exactly one native scene-wide terrain
  matches its neutral height-map digest; and no USD or primitive ground support
  duplicates it or the URDF robot geometry.
- [-] Deterministic regeneration, Genesis numeric/image tolerances and numeric
  performance budgets pass on the named runner.
- [ ] A fresh reviewer inspects every fixed business/reference site and the
  stratified procedural sample as actual 3D renders.
- [-] The command exits non-zero for missing evidence, stale digests, invalid or
  unsupported required geometry, licensing/pin failures, visual defects,
  task-oracle failures and budget regressions.
- [-] `just check` and every canonical M8 acceptance scenario pass.

The detailed inventories remain in the M8 task and linked Dublin, Tralee,
backyard, window, terrain and rendering research checklists. This plan changes
delivery order and proof quality; it removes no named business requirement.

## Final Decision

M8 is accepted only when the four foundation batches, all nine 3D object
batches, their independent visual reviews, the 1,000-environment synthesis
corpus and the final qualification gate pass. Intermediate schemas, debug
drawings, prototype generators, individual attractive renders and green unit
tests are useful work but are not the milestone outcome.
