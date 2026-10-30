# M8 O1 Terrain Visual Review

Status: accepted O1 evidence. The product owner reaccepted the corrected
current revision as-is on 2026-07-17 after the road, reference-ground,
corner-road, and terrain-material-axis follow-ups. The historical rows below
remain the defect and remediation record; the current-revision acceptance here
and in the delivery tracker is authoritative.

## Superseded 30-Degree Review

- Render command: `uv run robot-cleaner render-m8-o1-street-base --seed 202
  --profile dublin-raised-basement-terrace --frontage-grade-deg 30 --output-dir
  /tmp/m8-o1-grade-30-kinematic-v6-20260714`
- Runtime materialization: `KINEMATIC_VISUAL`, collision disabled. This is an
  actual Genesis camera review only; it is not collision evidence.
- Scene digest:
  `71c6e66db65fcda75cb29ff61bc7c029fd2a166cf044c87c54332165525e02d1`
- Stage inventory digest:
  `f65ea0168821e6ac923a52d2ebbfad4be89b068b129ecdda07e850723c487ea1`
- Sidecar inventory digest:
  `0f3ee3b39af04f0e10be4f18a5c3d43190a26acbf2f4ff9de5ee895ddb5c6eb4`
- Materialized terrain digest:
  `2b5717417f7b6dd1361548fd53b8c5d6453c062c636f372f95b6ff445f70f7c7`

This v1 review is superseded by the `m8-o1-runtime-review-v2` camera revision.
The old camera configuration was not part of the scene digest, so a view change
must invalidate it explicitly.

## Kinematic Review Scope

The fast camera portfolio deliberately contains only shaded, semantic-ID,
normal, edge, and world-bounds views. It does not emit a colour-coded
"collision" image, because KinematicEntity review scenes have collision
disabled and such an image would merely visualise declared roles rather than
actual Genesis collision geometry. Collision/SDF evidence is a separate rigid
validation record and is still required before O1 can be accepted.

Opened at original detail:

- `road-facing-grade-elevation-{shaded,semantic-id}.png`;
- `side-grade-elevation-{shaded,semantic-id}.png`; and
- `foundation-entrance-path-join-close-up-shaded.png`.

The evidence measures the road datum at `(5.75, -4.79, 0.10)`, the plumb
house-pad datum at `(5.75, 6.96, 6.8839)`, and a `30.0 degree` macro grade.
All named road/drive/stair/path/foundation joins are within the recorded
`0.010 m` tolerance. The access decision is manual-required, with no safe
direct drive.

## Defects And Resolution

| Digest state | Finding | Resolution | Status |
| --- | --- | --- | --- |
| Reviews before `71c6e66d` | The full-width retaining faces obscured the central stair and read as a single solid wall. | Replaced each full-width face with a west/east pair that flanks the central stair. | Invalidated by the current digest. |
| `71c6e66d` / v1 | The actual road-facing and side-elevation renders expose a central non-drivable stair, two retained terrace sides, a level lower apron, and a raised house pad. | Invalidated by the v2 camera revision. | Invalidated. |
| v2 fresh grade reviews | `/tmp/m8-o1-grade-3-fresh-0757-20260714` and `/tmp/m8-o1-grade-12-fresh-0800-20260714` were created after the camera revision and opened at original detail. Their side-elevation views expose the 3-degree continuous slope and 12-degree slope-plus-step/landing topology. | Keep all O1 views pending until the seven fixed terrain-family portfolios are fresh and an independent reviewer evaluates the current digest. | Pending; not accepted. |
| Cross-slope `c8e6860e` / review `278f813f` | Opened `/tmp/m8-o1-terrain-cross-fresh-v2-0825-20260714/{road-facing-grade-elevation,side-grade-elevation,foundation-entrance-path-join-close-up}-{shaded,normal,edge,semantic-id}.png` at original detail. The actual Genesis views show a continuous road/footpath/kerb/drive/drain/plinth/path assembly, and the normal and edge passes show the cross-slope without a visible crack, hidden planar ramp, or floating join. | Preserve this digest-bound review as pending only; its manifest is `1742bf9daccdb9fd77cff7b37c2836e7e2b13f22c64dd95eb230e588185da588`, but rigid collision/SDF validation and the remaining terrain cases are not complete. | Pending; not accepted. |
| Rigid collision `1532d504` / `4b03dcad` | Opened every original-detail frame in `/tmp/m8-o1-rigid-collision-full-20260714`: street overview; six elevations; top/bottom; both obliques; road-facing; side-grade; robot-height; and foundation/path close-up. The manifest lists the native terrain, plinth, drain, drive, paths, footpaths, kerbs and verges as actual Genesis `RigidEntity` objects, with collision enabled. The road is visibly blue because its declared runtime role is Kinematic, not a disguised rigid-collision result. | This is valid collision-binding evidence only. Its yellow collision material obscures visual surface/join quality, so it does not replace the shaded/normal/edge portfolios or prove a crack-free join. Keep it alongside, not in place of, those reviews. | Pending; not accepted. |
| 12-degree `07c033cf` / review `de4b99c2`; 30-degree `e3b38610` / review `816b8f57` | Opened the current full-portfolio road-facing, side-elevation, oblique and foundation/path close-up Genesis images at original detail. The 12-degree path/landing visibly hangs over the ground profile, and the 30-degree plinth/path/terrace assembly has exposed dark voids rather than a continuous terrain or explicit structural support join. Semantic images prove the affected pixels are actual runtime entities; they do not make the physical gap acceptable. | Reject these grade portfolios for O1 acceptance. Repair the compiler-owned ground/retaining/support geometry so every visible hardscape and foundation edge either contacts sampled terrain within tolerance or has an explicit, grounded structural support. Regenerate every grade review and the rigid collision portfolio after the scene digest changes. | Open defect; all current O1 grade reviews invalid for acceptance. |
| Support repair, not yet portfolio-reviewed | Opened the actual Genesis original-detail `frontage-grade-join-close-up` shaded, normal and edge frames after the compiler repair. At 12 degrees, four distinct treads now rise from the approach into the landing rather than being buried in the slope. At 30 degrees, the named `site.grade.entrance-path-support` continues from the lower stair datum to the underside of the entrance path; the former dark void is no longer exposed in the low close-up or side elevation. | The repair is a named collidable component change, so it invalidates every prior O1 visual and collision artifact. Regenerate the complete ten-case visual portfolio and the rigid collision portfolio, then conduct fresh original-detail and independent review. | Pending; not accepted. |
| Full v4 visual portfolio; grade scenes `85138034fd03` (12-degree) and `e88627cd08cc` (30-degree) | Validated all ten manifests in `/tmp/m8-o1-terrain-cases-v4-20260714`: every case contains 14 actual Genesis camera views, five passes, 71 PNGs including the canonical image, and matching SHA-256 artifact digests. Opened all 14 original-detail shaded views for both changed grades. The 12-degree frontage close-up and foundation/path view show four exposed, ordered treads between the drive and the landing; the prior buried-tread defect is absent. The 30-degree street, front, both side, top/bottom, oblique, robot-height, grade-elevation, and both join views show a discrete stair run, flanking terraces/retaining elements, and one continuous central support wall below the final entrance path. No former floating path edge is visible. | The visual component repair is sufficient to close the reported buried/floating-join defect, subject to independent review. The broad O1 batch remains pending because all required 3D object acceptance and independent review conditions have not yet been completed. | Implementer visual review: PASS for repaired joins; O1 not accepted. |
| Rigid collision refresh; grade scenes `85138034fd03` (12-degree) and `e88627cd08cc` (30-degree) | Generated `/tmp/m8-o1-rigid-collision-v2-20260714/{frontage-12-degree,frontage-30-degree}` through the actual rigid Genesis materialization. Each manifest contains all 14 canonical collision frames with matching digests. The 30-degree manifest binds `site.grade.entrance-path-support` to `RigidEntity`; all required collidable scene members are likewise rigid. Opened the original-detail grade close-up, road-facing, side-elevation, and foundation/path collision frames. The yellow collision material confirms collision binding but is not used to judge material or surface quality. | Retain this as collision-only evidence alongside v4 Kinematic visual evidence. A separate reviewer must inspect the complete current portfolio before O1's tracker status changes. | Implementer collision review: PASS for the changed 12/30-degree collision bindings; O1 not accepted. |
| Superseded v4 30-degree review | A human review correctly identified a dark, apparently open volume directly behind the upper stair. The frame was rendered from separate terrain-profile patches even though O1 had already materialized one compiled height field. The final entrance-path support also did not cover the upper platform on either side of the access path. This invalidates the former v4 visual and collision approval claims for the 30-degree case. | Bind the Kinematic review to the exact `HeightFieldTerrain` materialized for O1 evidence, render the terrain's real boundary faces, and add adjacent west/east `site.grade.upper-platform-fill` collidable volumes beside the named central entrance-path support. The three volumes tile the final run from the lower terrain datum to the path underside without overlap. | Corrected implementation; not accepted. |
| Compiled-field steep repair `d37e3f30` / terrain `2b571741` | Generated `/tmp/m8-o1-steep-compiled-terrain-20260714` with seed `202`, `dublin-raised-basement-terrace`, and a 30-degree frontage grade. The manifest has all 14 views, five Kinematic review passes, and 71 matching artifact digests. Opened all shaded frames and the frontage grade close-up's shaded, normal, edge, semantic-ID, and world-bounds frames at original detail. The former black void behind the upper stair is absent: the stair terminates at a continuous retained band, whose central support and adjacent flank fills meet exactly. The normal and edge passes show continuous rendered faces rather than the detached top-only terrain patch. The 30-degree terrain face remains intentionally stark, so this is a structural repair record, not a claim of final scene-quality acceptance. Generated `/tmp/m8-o1-steep-compiled-terrain-rigid-full-20260714` from the same digest: its 14 collision frames have matching hashes and bind 42 required collidable semantic IDs as `RigidEntity`. Opened all 14 original-detail collision frames; they show the same continuous retained region, although their yellow collision material is intentionally unsuitable for visual-quality judgment. | The targeted corrected collision review passed (`1 passed in 218.41s`) and the Kinematic compiled-field binding test passed (`1 passed in 106.89s`). The full collision set is complete. Independent review remains required before any O1 status change. | Implementer structural/collision review: PASS for the reported void; O1 not accepted. |
| Superseded 12-degree `d37e3f30` review | A human review identified that the driveway's visible side face cut diagonally into the grass. The former compiler derived the driveway and entrance-path slopes from the road-centre datum, while the materialized terrain begins its exposed climb at the road's upper edge. The two planes therefore were not parallel. | The moderate-grade compiler now derives each hardscape walking plane from the same road-edge-to-house-pad grade and places it 15 mm above the terrain to prevent coplanar z-fighting. `test_o1_moderate_hardscape_walking_planes_follow_materialized_grade` samples both ends of both slabs against the materialized terrain. | Prior 12-degree visual evidence invalidated. |
| Corrected 12-degree parallel hardscape review | Generated `/tmp/m8-o1-moderate-parallel-offset-20260714` with seed `3012`, `dublin-raised-basement-terrace`, and a 12-degree frontage grade. Opened all 14 original-detail shaded frames and the normal close-up. The driveway's previously triangular buried face is absent; the driveway and entrance-path surface follow the surrounding grade with a narrow, consistent visible construction separation rather than a wedge. This record evaluates the repaired slab/terrain relation only. | `uv run pytest tests/genesis/geometry/test_terrain_evidence.py -q` passes 10 tests. Regenerate collision evidence from the new digest before O1 acceptance. | Implementer structural review: PASS for parallel slab/terrain relation; O1 not accepted. |
| Superseded steep `d37e3f30` review | Human review correctly rejected the 30-degree scene's approximately 6.8 m road-to-pad elevation and nineteen very tall stairs. The nominal 30-degree macro request was applied across the entire road-centre-to-house run, then compressed into the much shorter explicit stair run, producing a roughly 54-degree stair assembly. | The terrain contract now treats 30 degrees as requested *local* steep-access severity. The realized road-to-pad rise is capped at 1.5 m, and a 2.5 m grid-aligned stair run carries that rise as ten 150 mm risers and 250 mm treads (about 31 degrees). The overlay names requested local grade, realized macro grade, and cap rather than labelling the capped scene falsely as a 30-degree macro grade. | Prior steep portfolio invalidated. |
| Capped steep review, pending complete portfolio | Generated `/tmp/m8-o1-steep-capped-v2-20260714` with seed `3030`, `dublin-raised-basement-terrace`, and requested 30-degree steep access. Opened original-detail street overview, side elevation, frontage grade close-up, and normal close-up. The stair rise is visibly residential-scale and the former whole-site cliff is absent. The normal pass exposes the discrete actual treads and retained band. | Complete the changed-digest visual and collision portfolios, then conduct independent review. | Implementer spot review: PASS for cap and stair scale; O1 not accepted. |
| Varied native lawn relief, current working digest | Generated `/tmp/m8-o1-steep-varied-terrain-v3-20260714` with seed `3030`, `dublin-raised-basement-terrace`, and requested 30-degree steep access. The complete portfolio contains 14 actual Genesis Kinematic camera views and five review passes. All 14 shaded frames plus the side-elevation normal and edge overlays were opened at original detail. The west lawn is a native Genesis `wave_terrain` region with a sampled 0.235 m range; the east lawn is a separate native Genesis `random_uniform_terrain` region with a 0.040 m range. Roads, paths, stairs, and plinth are masked support zones, and the executable check verifies their unchanged road/plinth terrain relation. The renderer now also grounds customer context both upward and downward against the compiled field, preventing rough-ground depressions from leaving it floating. | The current actual view demonstrates different terrain roughness without terrain intersecting the engineered support. The relief regions are still visibly regular in several overhead/oblique views, so this is a corrective terrain-field record only—not a final natural-landscape or O1 acceptance claim. Future garden/vegetation composition must soften the remaining regularity and every prior O1 visual/collision approval is invalidated by the new terrain digest. | Implementer visual review: PASS for roughness/support separation; O1 not accepted. |
| Seed-varying `random_uniform_terrain`, current working digest | Generated `/tmp/m8-o1-steep-random-uniform-v1-20260714` with seed `3030`, `dublin-raised-basement-terrace`, and requested 30-degree steep access. Opened original-detail street overview, top, side-elevation, both obliques, and side-elevation normal. The primary lawn is now the actual Genesis `random_uniform_terrain` family at ±0.12 m with 0.75 m source spacing; the secondary lawn is ±0.06 m with 0.50 m source spacing. The normal pass shows the primary lawn's irregular local normals. `randomize=True` consumes Genesis's profile-seeded stream, and `test_o1_random_uniform_lawn_relief_changes_with_the_profile_seed` proves two fixed profile seeds do not reuse the same compiled height field. | This invalidates the preceding wave-primary terrain review. It is the required rugged, seed-varying terrain mechanism for climbing evaluation, with engineered support masks retained. The native relief regions still need composition with the eventual garden/vegetation scene before natural-scene acceptance. | Implementer visual review: PASS for random-uniform ruggedness; O1 not accepted. |
| Signed-map review `f0a99855` / terrain `24df1143` | Opened the fresh original-detail Genesis Kinematic portfolio at `/tmp/m8-o1-downhill-review-20260714` for fixed `-12°`. The street, top, and oblique views prove this is the actual site-wide terrain mesh, but the entrance close-up exposes detached elevated treads above a downhill driveway. The normal and edge passes show that this is a geometric gap, not a shading artefact. The O1 stage intentionally contains only the foundation/support assembly; it is therefore not a complete residential-scene review. | Reject this portfolio for acceptance. The moderate-step compiler incorrectly used a rolled driveway AABB's maximum Z, which is the opposite/uphill endpoint for a negative roll. Derive the physical walking surface at the actual route endpoint, add a signed regression test, then regenerate every changed-digest review. Complete-house visual review belongs to the integrated O1+O2/O3 scene and cannot be claimed from O1 alone. | Open defect; repair pending fresh render. |
| Downhill tread repair, review v3 `ce1bdf75` / terrain `24df1143` | Generated `/tmp/m8-o1-downhill-review-camera-v3-20260714` for the same fixed `-12°` site after deriving the moderate-step datum from the physical rolled driveway surface rather than its AABB. Opened all fourteen original-detail shaded Genesis views and the grade/join normal, edge, and semantic-ID overlays. The four formerly detached treads now descend continuously from the driveway toward the lower landing; the normal and edge frames show their actual geometry rather than an apparent lighting fix. The road-facing elevation still devoted too much of its frame to the opaque road slab, making the descent insufficiently inspectable. | Preserve the repaired-tread observation, but invalidate v3 as the visual-elevation portfolio because the camera configuration changed again. The render is Kinematic visual-only and does not replace rigid collision evidence. | Implementer PASS for tread repair; v3 camera review invalidated. |
| Current downhill review v4 `ce1bdf75` / review `cebd0766` / terrain `24df1143` | Generated `/tmp/m8-o1-downhill-review-camera-v4-20260714` with seed `202`, `dublin-raised-basement-terrace`, and `-12°`. Its manifest records 14 actual Genesis Kinematic camera views, five review passes, and 71 SHA-256-bound artifacts. Opened every shaded view at original detail, plus original-detail normal, edge, and semantic-ID overlays for road-facing grade elevation, side grade elevation, frontage-grade join, and foundation/entrance-path join. The road-facing view now targets the house-pad datum across the whole road-to-pad run; it visibly includes road, driveway, entrance transition, and pad instead of a road-only frame. The repaired downhill stair sequence remains grounded and ordered in the two join views; no former detached elevated tread is visible. The semantic colours are diagnostic IDs only, not material or collision evidence. The `bottom` view remains an intentionally dark terrain underside and is not used for surface-quality judgment. | This is a fresh implementer visual record for the signed-tread and camera fixes only. It invalidates the v2/v3 view configuration. It does **not** accept O1: the stage intentionally contains only O1 ground/foundation components, the six signed-grade and terrain-family portfolios still require fresh review under this configuration, rigid review must be refreshed for any changed geometry, and independent acceptance remains required. | Implementer visual PASS for the repaired `-12°` transition and review framing; O1 not accepted. |
| Height-map support and roughness repair, pending visual refresh | The complete executable O1 evidence suite initially exposed three defects: a rotated driveway/path was written into the one height map as a flat AABB lower face; steep foundation corners above retained fill were incorrectly judged against bare terrain only; and east-lawn "roughness" included the smooth macro frontage rise while the native random-uniform source had no regional amplitude variation. The compiler now writes each sloped hardscape's physical walking plane minus the recorded 15 mm construction separation, anchors the customer drive at its actual crossing boundary, accepts only named retained fills as steep foundation support, and smoothly attenuates the same Genesis-generated relief field east of the plinth. `uv run --locked pytest tests/genesis/geometry/test_terrain_evidence.py -q` passes all 17 tests. | These changes alter the canonical single height map and scene digest. Therefore every prior O1 Kinematic and rigid portfolio—including v4 above—is invalid for acceptance. Regenerate and inspect fresh `-30`, `-12`, `-3`, `3`, `12`, `30`, and terrain-family evidence before recording any visual pass. | Machine evidence PASS; visual evidence pending refresh. |
| Rebased v6 downhill review `08d24287` / terrain `55c8c019` | Generated `/tmp/m8-o1-downhill-support-v6-20260714` with seed `202`, `dublin-raised-basement-terrace`, and `-12°`. The manifest binds 14 actual Genesis Kinematic views, five passes, and 71 SHA-256-bound artifacts to terrain adapter revision `m8-o1-genesis-terrain-v6`. Opened all fourteen shaded images and original-detail normal, edge, and semantic-ID overlays for the road-facing, side-grade, frontage-grade, and foundation/path joins. The road-to-pad camera framing and the signed tread sequence remain inspectable, but the foundation/path close-up and frontage-grade overlays expose a thin entrance landing/path assembly with an unsupported-looking void below it. | Reject this portfolio for O1 visual acceptance. The current hardscape-plane height-map repair does not provide an explicit inspectable support component for the moderate signed landing/step transition. Repair the compiler-owned moderate support geometry, add a signed terrain/contact regression, and invalidate this v6 portfolio and collision evidence when its scene digest changes. The bright pink pixels appear only in the semantic-ID diagnostic overlay; they are not material evidence. | Open defect; no O1 acceptance. |
| Moderate component and ownership repair, v7 pending visual refresh | The moderate compiler now partitions the access route into the inclined driveway, four discrete treads, and one level `terrain.entrance-path` landing; it no longer overlays the stair run with a second sloped path. Named `site.grade.entrance-step-support.*` components carry each raised tread to a shared grounded stair datum. The canonical terrain owner order lets those supports override the coarser overlapping driveway sample, while the level landing owns its lower support face. The signed regression checks the actual materialized Genesis height field and exact support-to-tread contacts; `just check` and all 17 O1 terrain-evidence tests pass. | This changes the canonical terrain field and advances its cache revision to `m8-o1-genesis-terrain-v7`. All v6 Kinematic and rigid evidence remains invalid. Regenerate the full review configuration, open every prescribed view and overlay at original detail, and reject or resolve any remaining visual defect before the PR can merge. | Machine evidence PASS; visual evidence pending. |
| Repaired v7 downhill review `a27a148b` / terrain `1d6b913b` | Generated `/tmp/m8-o1-downhill-support-v7-20260715` with seed `202`, `dublin-raised-basement-terrace`, and `-12°`. The manifest binds 14 actual Genesis Kinematic views, five passes, and 71 SHA-256-bound artifacts to terrain revision v7. Opened all 14 shaded frames at original detail, then original-detail normal, edge, semantic-ID, and world-bounds overlays for the road-facing, side-grade, frontage-grade, and foundation/entrance-path joins. The former duplicate sloped entrance slab is absent. The four discrete treads and their three visible vertical support faces terminate in one level landing; the bounds overlay confirms the support-to-tread contacts and the terrain-owned landing base. No visual floating gap remains at the repaired transition. | Retain this as a targeted implementer visual PASS for the `-12°` component repair. It is Kinematic-only and cannot replace collision evidence. Its changed digest still requires fresh fixed-case/terrain-family and rigid portfolios before independent O1 acceptance. Semantic-ID colours remain diagnostics only. | Implementer visual PASS for repaired `-12°`; O1 not accepted. |
| Signed steep downhill repair `37ee423b` / terrain `4f41853c` | The original `-30°` render failed closed because O1 evidence demanded uphill retained fills although the signed downhill branch deliberately grounds its final path directly on the native upper pad. Evidence now records `steep-downhill-entrance-path-to-terrain`; its measured separation is effectively zero and valid. Generated `/tmp/m8-o1-negative-30-v7-20260715` and opened the original-detail road-facing, side-grade, and both entrance join shaded frames. The capped stair and final path are grounded; no fictitious uphill fill is presented. | `test_o1_downhill_steep_path_uses_measured_native_terrain_support` passes. This is a signed-branch repair, not a waiver of the uphill retained-fill requirement. Complete the remaining prescribed full views/overlays and independent review before O1 acceptance. | Implementer targeted PASS; O1 not accepted. |
| v7 signed rigid collision review | Generated `/tmp/m8-o1-rigid-negative12-v7-20260715` for scene `a27a148b` and `/tmp/m8-o1-rigid-negative30-v7-20260715` for scene `37ee423b`. Their manifests bind 19 and 30 required collidable semantic IDs respectively to actual Genesis `RigidEntity` members, with collision enabled and 14 digest-bound collision frames per case. Opened original-detail road-facing, side-grade, foundation/path, and frontage-grade collision frames for `-12°`; collision material preserves the repaired support geometry. | Collision images are retained as binding evidence only—the yellow diagnostic material cannot establish surface quality. Full signed-case and terrain-family collision coverage plus independent review remain required. | Implementer collision PASS for changed signed cases; O1 not accepted. |
| Signed v7 follow-up review: `-3°` scene `14114897`; `-30°` scene `37ee423b` | Opened every original-detail shaded Kinematic frame for both signed cases: overview; front/rear/left/right; top/bottom; both obliques; road-facing; side-grade; robot-height; and both join close-ups. For `-3°`, also opened the normal, edge, and semantic-ID diagnostics at both join views and the road-facing grade view. The apparent dark line below the exposed plinth is its vertical face/shadow, not a floating gap: machine evidence measures foundation-to-terrain separation at `0.000791 m` and path-to-foundation separation at numerical zero. Opened original-detail RigidEntity collision overlays for road-facing, side-grade, foundation/path, and frontage-grade joins for both signed cases; their diagnostic colours are collision-role output, not materials. The complete executable terrain-evidence regression suite passes (`18 passed` in `856.35 s`). | The `-3°` continuous-slope and `-30°` discrete-stair variants are now visually traceable as actual Genesis scenes. This follow-up does not claim complete overlay coverage or acceptance: every fresh fixed-grade and terrain-family portfolio still needs its prescribed original-detail review, collision coverage, and independent acceptance. | Implementer targeted visual/collision PASS; O1 not accepted. |
| Loader terrain-profile fallback | The generic Genesis USD loader retained a legacy `terrain_profile` path that could create several native terrain patches for a graded scene. The current O1 review passed a compiled height field and did not take that path, but leaving the fallback intact contradicted the O1 requirement that every materialization contain exactly one collision-bearing height map and one native Terrain. | The loader now treats a terrain profile as descriptive metadata only: it requires the caller's already compiled height field, builds exactly one `m8.native.terrain`, and rejects profile-only requests with `GENESIS_TERRAIN_PROFILE_REQUIRES_COMPILED_HEIGHT_FIELD`. New runtime tests prove both the one-terrain result and the stable rejection. This changes materialization authority rather than visible O1 review geometry, so existing v7 image digests remain applicable. | Implementer machine-contract repair; O1 not accepted. |
| Natural-ground material review v5, pending fresh portfolio | The v7 stage correctly used one native terrain and represented road, path, plinth, and drainage geometry, but its native terrain was given one flat green diffuse colour. The actual garden material regions—grass, soil/dirt, and compact/loose gravel or mud—were therefore not visually distinguishable. A successful PNG would not prove the material requirement. | The Kinematic Genesis terrain now receives a deterministic raster texture built from the compiled scene's garden-region polygons, while collision, height samples, ownership, and support remain the same canonical terrain. `m8-o1-runtime-review-v5` records the SHA-256 of that exact texture and refuses to reuse any artifact whose texture digest differs. This intentionally invalidates every v4/v7 visual material review. Generate the full signed-grade and terrain-family v5 portfolios, open all prescribed views and overlays at original detail, and record observed defects before any acceptance claim. | Open material-evidence defect; O1 not accepted. |
| Representative v5 material render `495675fe` / texture `3b582d25` | Generated `/tmp/m8-o1-material-debug-20260715` for seed `4`, `dublin-raised-basement-terrace`, and level frontage. Opened original-detail street-overview, top, rear, and both oblique shaded Genesis frames. The texture renders directly on the one native terrain: the formerly uniform green ground now contains a dark brown soil bed and a separately coloured rear material zone. The corrected precedence is machine-checked so root/lawn polygons cannot overwrite named bed/rear regions. This sample has no pink material; any future pink pixels remain semantic-ID diagnostics only. | Treat this only as a representative renderer check. It proves the material map is actual Genesis terrain appearance, not a tag or 2D schematic, but it is not the required fixed-grade or terrain-family visual portfolio. The O1 scene remains intentionally limited to O1 site/foundation geometry; an integrated house review is owned by subsequent batches. | Implementer spot review: PASS for material-region visibility; O1 not accepted. |
| Fresh v5 fixed-grade and terrain-family portfolio | Generated ten terrain-family/positive-grade portfolios in `/tmp/m8-o1-terrain-cases-v5-material-20260715` and signed negative fixed-grade portfolios in `/tmp/m8-o1-negative-{3,12,30}-v5-material-20260715`, all through actual Genesis `KinematicEntity` materialization. The 13 manifests are revision `m8-o1-runtime-review-v5`; each binds 14 canonical camera views, the five required rendered passes, and 71 SHA-256-checked artifacts (923 total; all digests verified). Opened every original-detail shaded, edge, normal, semantic-ID, and world-bounds view for terrain cases 0--6, +3, +12, +30, and -3, -12, -30. Case 3 is the zero-grade uneven/noise profile: its road-to-house transition is continuous and its overlays consistently identify the road, verges, driveway, path, foundation, and support bounds. Case 4 retains visibly distinct brown soil and grey gravel/compact regions, and its diagnostic views show a continuous transition and stable component bounds. Case 5 is the cambered-drive moderate downhill branch: its four named stair supports and treads are discrete, connected elements ending at the named landing, with ordered bounds and no visible detached tread or support gap. Case 6 is the mixed-edge stepped-transition branch: its five individual treads, named support volumes, and landing are continuous in the geometry, normal, semantic-ID, and bounds passes. The +3-degree continuous-slope case's road, kerb, driveway, entrance path, and plinth are continuously joined in every diagnostic pass. The +12-degree request compiles to a 7.1-degree capped rise with three named supports/treads and a landing; the four diagnostic passes show the road, kerb, driveway, steps, path, and plinth in ordered, continuous bounds. The +30-degree request compiles to a 7.1-degree capped rise with retaining terraces, nine separately named stair elements, and named upper-platform fill; each remains present and continuous in the four diagnostic passes. In the -30 request, the compiled 7.3-degree capped rise, retaining terraces, all nine individual stair elements, plinth, drain, crossing, kerb, road, and terrain-region identities remain present in the respective diagnostic passes; no new gap, floating element, or incorrect pink shaded material was found. The level/uneven/gravel/mixed cases show one continuous native terrain around the plinth, road, crossing, footpath, kerb, and drain; gravel-dirt visibly retains a brown soil region and grey compact/gravel region rather than reverting to uniform green. The 30-degree-request cases show capped residential steps and supporting/retaining elements, not an extreme whole-site ramp. The underside views are intentionally dark terrain boundary views and are not surface-material judgments. | This completes an implementer inspection of every required camera view and diagnostic overlay for all v5 terrain portfolios. Kinematic renders remain visual-only and do not establish collision. The Genesis warning about a non-watertight mesh was emitted during Kinematic construction; it is recorded for investigation rather than treated as a collision pass. No O1 acceptance, tracker change, or merge claim follows from this row. | Implementer visual material/geometry review: full portfolio PASS; O1 not accepted. |
| Fresh v5 full RigidEntity collision portfolio | Generated `/tmp/m8-o1-rigid-v5-material-20260715` in one isolated actual Genesis `RigidEntity` materialization per case for terrain cases 0--6 and fixed grades `-30`, `-12`, `-3`, `+3`, `+12`, and `+30`. A machine verifier checked all 13 manifests and their 182 collision images: each has the canonical 14 camera names, collision enabled, non-empty rigid collision identifiers whose runtime types are `RigidEntity`, and matching SHA-256 file digests. Opened every one of those 182 rasters at original detail. Across the terrain-family and signed-grade cases, the native terrain, plinth, drain, driveway, paths, crossing/kerb/footpath, stair supports/treads, retained fills, terraces, and landings remain represented in the collision pass; the capped `+30` and `-30` cases visibly retain their discrete stair and terrace assemblies. No detached or missing collision member was observed in these diagnostic views. The yellow collision appearance and blue road are role diagnostics: yellow is the rigid collision display and blue is the road's declared Kinematic runtime role, not physical surface material. | This is collision-binding evidence only and does not replace the v5 Kinematic shaded/normal/edge material and join review. A minimal Genesis scene containing only a native `Terrain` emitted the same non-watertight-mesh/inertial convex-hull warning, while the O1 exported collidable components are boxes. It is therefore documented as a native-terrain inertial fallback rather than attributed to a defective O1 component, and is not counted as collision-quality approval. No tracker update, O1 acceptance, or merge claim follows from this row. | Implementer collision-binding review: full portfolio PASS; O1 not accepted. |
| Current-digest independent rerun on 2026-07-17 | The canonical `just render-m8-o1-terrain-cases` command rendered the seed-0 flat case, then failed before Genesis materialization of seed 1 with `O1_STREET_BASE_MISSING_REQUIRED_GEOMETRY`. Seeds 1 and 2 intentionally have no driveway, but retain the required public road and customer entrance path. The OpenUSD exporter incorrectly treated `terrain.driveway` as mandatory even though O1 terrain evidence and camera selection explicitly support no-drive sites. | Require `site.road` and `terrain.entrance-path`, keep the driveway/crossing pair optional, and cover successful no-drive export plus stable failures for either truly required member. The focused OpenUSD and complete 20-test terrain-evidence suites pass after the repair. The failed rerun invalidates reuse of old `/tmp` review claims; regenerate current visual and rigid portfolios before independent acceptance. | Machine-contract repair PASS; O1 remains unaccepted pending fresh portfolios. |
| Post-repair v5/v7 full portfolio on 2026-07-17 | Regenerated the seven fixed terrain families and all six signed-grade cases under `artifacts/milestone-8/o1-independent-20260717`. The 13 Kinematic manifests use review revision `m8-o1-runtime-review-v5` and terrain revision `m8-o1-genesis-terrain-v7`; each contains 14 actual Genesis camera views, five passes, and 71 image digests. The 13 rigid manifests contain the same 14 views with collision enabled, one native `Terrain`, and every declared collision member bound to `RigidEntity`; `site.road` remains deliberately excluded Kinematic context. Rehashing all 1,105 visual and rigid images passed, and every visual/rigid pair has the same scene-spec digest. Opened lossless original-resolution sheets preserving every 960 x 720 source image for all shaded views, the normal/edge/semantic-ID/world-bounds join diagnostics, and all rigid views. The flat, longitudinal, cross-slope, uneven, gravel/dirt, cambered, and mixed-edge cases retain continuous terrain and explicit supports. The signed `3`/`12` cases preserve their continuous or stepped transitions, while both requested `30-degree` cases use capped terraces, retaining members, and discrete stairs rather than a traversable whole-site ramp. Soil and compact/gravel regions remain visibly distinct. No shaded-only support, collision-only obstruction, detached member, crack, false ramp, unexplained overlap, or floating edge was observed. The native Genesis Terrain emitted the already-isolated non-watertight/inertial-fallback warning; exported O1 component geometry remains boxes, so the warning is retained as a diagnostic and not treated as visual-quality evidence. | This review repaired the no-drive exporter before regenerating the portfolio, so it is implementation evidence rather than the fresh independent acceptance required by the tracker. Preserve the worktree artifacts for reviewer access, merge the repair and reproducible rigid-review command, then rerun or rehash the current-digest portfolio in a fresh context before changing O1's status. | Implementer full visual/collision PASS; O1 remains unaccepted pending merge and independent review. |

The incomplete `/tmp/m8-o1-terrain-cases-v1-20260714` portfolio was terminated
before completion and is not evidence. Render success, this record, manifest
digests, and semantic colours do not substitute for the required independent
visual acceptance.

## Independent acceptance — 2026-07-17

Verdict: `PASS` at merged revision
`2ca30a829313f3a2810b113ef2566e81574757b7` from
[PR #128](https://github.com/MRiabov/robot_cleaner/pull/128).

A fresh reviewer used a separate acceptance worktree and independently rehashed
all 1,105 manifest-bound visual and rigid images retained in the implementer's
untouched `artifacts/milestone-8/o1-independent-20260717` portfolio. All 26
manifests have the required 14 views, all 13 visual/rigid pairs share their
scene-specification digest, and fresh materialization from the audited merged
code reproduced every one of those 13 scene digests. The aggregate digest of
the sorted retained visual/rigid artifact tree is
`e9f2fe443a8b7cc105638592ccd3fd45f4046e8276cb5ba219a88af3b64e3153`.

The reviewer opened the lossless original-resolution shaded, join-diagnostic
and rigid-collision sheets for all seven terrain families and all signed
`-30`, `-12`, `-3`, `3`, `12` and requested-`30-degree` cases. The two no-drive
variants visibly omit the optional driveway/crossing without losing their road
or customer entrance path. Across the portfolio, the one native terrain,
foundation, public/customer joins, drains, kerbs, steps/supports, landings,
terraces and retaining members remain coherent between shaded and collision
views. Soil/dirt and compact/gravel regions remain visibly distinct. No new
crack, false ramp, floating or detached member, unexplained overlap, missing
collision member or collision-only obstruction was observed.

The exact passing current-revision checks were:

- `just check`;
- `uv run --locked pytest tests/environment_generation/test_street_base_stage.py
  tests/general/tooling/test_cli_environment_review.py -q` (`5 passed`);
- `uv run --locked pytest tests/genesis/geometry/test_terrain_evidence.py -q`
  (`20 passed`);
- the canonical CI-configured
  `tests/genesis/environment/test_street_base_review.py` selection with
  `-n 0 -m genesis` (`5 passed`, `5 deselected`); and
- the isolated
  `test_o1_profile_terrain_without_the_compiled_field_fails_closed`
  (`1 passed`).

The authoritative tracker records the criterion-by-criterion acceptance. This
review unblocks O2 only and does not accept or begin any later object batch.

## Post-acceptance road/drive remediation — 2026-07-17

Subsequent integrated O2 views exposed a defect that the accepted O1 portfolio
did not reveal clearly: `site.road`, `site.driveway.crossing`, and
`terrain.driveway` were materialized as thin boxes over the authoritative
height field. Low views showed their vertical side faces and, where the terrain
grade changed, an apparent floating gap. The neutral boxes remain bounded
ownership/planning metadata, but Genesis now maps those three semantics to the
one native terrain entity, paints their materials into its deterministic
texture, and compiles their declared walking planes directly into its height
samples. No duplicate visual or collision slab is created. Kerbs, footpaths,
steps, retained fills, and the entrance landing remain explicit geometry.

The change advances the terrain adapter to `m8-o1-genesis-terrain-v8` and the
visual review contract to `m8-o1-runtime-review-v6`; all v7/v5 visual and rigid
portfolios are therefore historical evidence only. The implementer generated
an actual Genesis Kinematic O1 review at
`/tmp/m8-o1-terrain-bound-surfaces-ours-20260717` and opened the original-detail
robot-height drive, road-facing elevation, street overview, and robot-height
normal frames. Road and drive material boundaries follow one continuous terrain
normal field with no former box sidewall. A separate integrated O2 Kinematic
review at `/tmp/m8-o2-terrain-bound-surfaces-ours-v2-20260717` was inspected at
original detail for street overview, north-east perspective, and foundation
join views; it likewise shows no raised road or driveway edge. These are
visual-only Kinematic checks and do not establish rigid collision acceptance.

Verdict: implementation visual PASS for the reported slab defect; O1 current
status is remediation pending fresh rigid evidence and independent review.

### Corner-road follow-up

The first remediation covered the common front road and drive semantics but
missed the profile-specific `reference.street.side-road`. Its fixed `x=14 m`
recipe ignored the sampled lot width and house translation. Across seeds
`0..99`, that legacy placement intersected the house in 40 Dublin corner-lot
scenes and 22 Tralee corner-lot scenes; in the retained Tralee O2 case it left
only 0.50 m between road and house. The apparent tarmac beneath the building in
oblique frames combined that bad placement with the house's cast shadow.

The side road is now placed beyond the sampled active-lot boundary plus the
same kerb, verge, and footpath reservation used at the frontage. A 200-scene
Dublin/Tralee sweep found zero overlaps, with minimum road-to-house clearances
of 2.17 m and 1.52 m respectively. The exact retained Tralee case now has
3.78 m clearance. `reference.street.side-road` is also a terrain-bound material
region mapped to `m8.native.terrain`, so Genesis no longer creates its legacy
box. An actual Genesis Kinematic review was rendered to
`/tmp/m8-corner-road-clearance-20260717`; the implementer inspected its shaded
and semantic top, right, street-overview, and north-east views at original
resolution. The tarmac is separated from the house by the side-lot/public-realm
buffer and follows the native relief; the dark area still touching the facade
in shaded views is shadow, not a road material region.

This follow-up advances the terrain adapter to `m8-o1-genesis-terrain-v9`, the
O1 review contract to `m8-o1-runtime-review-v7`, and the integrated O2 review
contract to `m8-o2-runtime-review-v6`. The global generator revision stays
unchanged so unrelated frozen qualification evidence is not relabelled; the
changed corner scenes still receive new content digests from their geometry.
Every earlier O1/O2 visual and rigid portfolio is historical evidence only.
Fresh rigid evidence and independent review remain required.

### Reference-ground follow-up

The post-merge O2 portfolio exposed three more profile-specific broad ground
finishes that were still emitted as legacy boxes:
`reference.access.side-drive`, `reference.garden.lawn`, and
`reference.terrain.gravel`. The Dublin-04 side drive was especially visible as
a pale raised slab with a vertical side face. These semantics now retain their
neutral planning bounds but alias the one `m8.native.terrain` entity and paint
their paving, grass, or compact-gravel material into its deterministic texture.
They no longer create visual or collision support geometry.

This advances the terrain adapter to `m8-o1-genesis-terrain-v10`, the O1 review
contract to `m8-o1-runtime-review-v8`, and the integrated O2 review contract to
`m8-o2-runtime-review-v7`. The focused texture and mapping regressions pass,
but fresh rigid evidence and independent O1 review are still required.

### Terrain-material axis follow-up

Human inspection of the retained O2 v8 Tralee corner-lot close-up correctly
identified tarmac apparently passing through the house. A shadow-disabled
actual-Genesis reproduction proved that the pixels were road material, not a
cast shadow. The material raster correctly converted the canonical terrain
`[x_index, y_index]` grid to image `[row, column]` order, but did not account
for the opposite vertical origins: Genesis terrain UV `v=0` is the minimum-y
edge, while image row zero is the texture top. The omission mirrored the
frontage-road mask across the terrain's y midpoint and into the house while
preserving a valid `193 x 193` shape.

The raster now converts x/y to image column/row and reverses the row direction
so minimum world y maps to the image bottom. It also uses independent x/y
dimensions. The corner-road regression samples the declared road centre using
that renderer-facing mapping and rejects every tarmac pixel inside the complete
house footprint; reference drive, lawn, gravel, frontage-road, crossing, and
customer-drive samples use the same contract. This is a visual-material
correction only: the one native terrain, height samples, collision, ownership,
and neutral road bounds are unchanged. It advances the O1 review contract to
`m8-o1-runtime-review-v9` and the integrated O2 review contract to
`m8-o2-runtime-review-v9`; every earlier material render is invalid.

### Current-revision product-owner reacceptance — 2026-07-17

Verdict: `PASS`. The product owner explicitly accepted O1 as-is at corrected
implementation head `64cff1a3f5622c90a5bf461712da2b789b92e3ac`. This restores
the batch acceptance invalidated when the previously reviewed terrain material
and placement behavior changed. The v9 actual-Genesis evidence verifies that
the reported road material no longer passes through either retained house and
that the one native terrain, collision surface, height samples, ownership, and
neutral planning bounds remain unchanged.

This acceptance is limited to O1. It does not accept later house-detail,
vegetation, asset, neighbourhood, task, robot-motion, or final M8 gates.
