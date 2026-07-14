# M8 O1 Terrain Visual Review

This is a defect record for the in-progress O1 terrain/street-base batch. It
does not accept O1 or change the delivery tracker.

## Superseded 30-Degree Review

- Render command: `uv run robot-cleaner render-m8-o1-street-base --seed 202
  --profile dublin-raised-basement-terrace --frontage-grade-deg 30 --output-dir
  /tmp/m8-o1-grade-30-kinematic-v6-20260714`
- Runtime materialization: `KINEMATIC_VISUAL`, collision disabled. This is an
  actual Genesis camera review only; it is not collision evidence.
- Scene digest: `71c6e66db65fcda75cb29ff61bc7c029fd2a166cf044c87c54332165525e02d1`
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

The incomplete `/tmp/m8-o1-terrain-cases-v1-20260714` portfolio was terminated
before completion and is not evidence. Render success, this record, manifest
digests, and semantic colours do not substitute for the required independent
visual acceptance.
