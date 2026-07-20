# M8 P3 Genesis Runtime Review Evidence

Status: accepted on 2026-07-14 after the merged v5 implementation and a fresh
independent original-detail review. The tracker records the acceptance against
the exact merged revision and its independently reproduced evidence.

## 2026-07-14 independent-review correction

The independent review of merged P3 revision `v4` rejected acceptance despite
all other portfolio checks passing: the six views labelled front, rear, left,
right, top, and bottom were ordinary Genesis pinhole views at 38 degrees, so
their perspective foreshortening could not support dimensional inspection.
Those v4 images and their review digest are invalid for P3 acceptance.

Genesis 1.2.2 has no orthographic camera model. Revision `v5` therefore uses
actual Genesis pinhole cameras 2,000 m from the fixture with a 0.35-degree
field of view for those six views. The manifest records
`ORTHOGRAPHIC_EQUIVALENT_PINHOLE`, camera pose, far plane, a conservative 12 m
depth extent, and the resulting maximum scale distortion below 0.7%. The two
three-quarter cameras remain explicitly `PERSPECTIVE_PINHOLE`. This is an
orthographic-equivalent calibration, not a diagram or post-projected image; all
v5 images require a fresh original-detail review.

## Scope and boundary

P3 makes review images accountable to the meshes loaded by Genesis. It does not
claim that the neutral P1/P2 fixture is a residential building, nor does it
approve its materials, UVs, glass, lighting, LODs, task readability, or any
later object batch. The fixture is deliberately small: its purpose is to prove
the review path and to make broken runtime geometry observable before O1–O9 use
it.

The retired `model_review` renderer remains an optional projected-bounds debug
tool. Its renderer revision contains `bounds-diagram`, its review unit is
rejected as `DEBUG_ONLY_EVIDENCE`, and attempting to create a qualifying record
now fails with `M8_DEBUG_DIAGRAM_CANNOT_WRITE_REVIEW_RECORD`. The typed runtime
evidence contract also rejects `BOUNDS_DIAGRAM` and
`RECONSTRUCTED_BOUNDS_IMAGE` with `P3_NON_RUNTIME_REVIEW_EVIDENCE:<kind>`.

## Reproduction and provenance

Run the corrected portfolio from the implementation commit:

```bash
just render-m8-runtime-review p1-fixture /tmp/m8-p3-runtime-review-v5-20260714
just render-m8-runtime-review-defects /tmp/m8-p3-defect-portfolio-20260714-v3
```

The first command writes 48 actual 960×720 Genesis-camera rasters: front,
rear, left, right, top, bottom, and opposing north-east/south-west views, each
in shaded, edge, normal, semantic-ID, world-bounds, and collision passes. The
manifest maps neutral semantic IDs through P2 USD prims to Genesis entity or
visual locators and binds every raster to a digest.

The inspected run recorded:

| Input | SHA-256 |
| --- | --- |
| runtime scene | `d7671fca5e044eabd4a0c30f5e761040b0bc0528f50a275aba7d3d0dc1009bc5` |
| runtime mapping | `913d49252ba28adc3e7cf517d0b01231687201151b9ba7504aff6511ef51a55b` |
| P3 v5 evidence | `0d6d23488552f68e8c7e121024664595ae0b28b5072aed711dab86914c9df4d7` |
| canonical camera-calibration record | `36e90d68ae2a4859eeefeee82e50af0d22cbf84bfd1a1408bd381c65b` |
| P2 stage inventory | `5c059634f872632afdc19ebcd1ae13c04260b653276e74ab18a62df09447e0b6` |
| P2 sidecar inventory | `4f6d5c1d3e4f94e08de807351c467837eb5278755481861770fa34737bd7cfff` |

Any runtime scene, mapping, or artifact digest change invalidates this review
run. Generated rasters are intentionally outside Git, under `/tmp`, and must
be regenerated for review.

The calibration digest is SHA-256 of UTF-8 JSON for `camera_calibrations` with
keys sorted, compact separators, and no trailing newline. This replaces the
former unbound `ddbad00…` shell-pipeline value, whose whitespace serialization
was not specified and therefore was not independently reproducible.

## Implementer original-detail inspection

On 2026-07-14, the implementing agent opened all 48 individual v5 rasters at
their original 960×720 detail, rather than inspecting a contact sheet.

- The shaded, edge, and normal passes show the same five P2 fixture meshes and
  terrain plane from all eight camera poses. The edge pass exposes the sloped
  member, extruded gable, nested cube, and imported mesh outlines; the normal
  pass uses normal-vector colours, which are diagnostic colours rather than
  real-world surface colours.
- The six elevation views have their calibrated 2,000 m, 0.35-degree pinhole
  pose in the manifest. Their fixed maximum 12 m reviewed depth gives less than
  0.7% projected scale variation, while the opposing three-quarter views remain
  visibly perspective Genesis camera images. No view is a post-projected or
  vector-like diagram.
- The semantic-ID pass contains an in-image legend for all five stable fixture
  IDs. The world-bounds pass lists each compiled P1 AABB in metres. The
  collision pass distinguishes collidable fixture objects from the visual-only
  imported mesh; it is an overlay pass, not a material-quality render.
- No blank raster, diagram, duplicated stage, or unexplained new geometry was
  observed. The fixture's deliberately simple neutral appearance is not a
  material or architectural acceptance claim.

The typed initial review verdicts are deliberately conservative. Geometry,
scale, attachment/support, intersections/floating, normals/topology, and
collision fit are `NOT_IMPLEMENTED` pending a named reviewer judgment from
those pixels. Material/UV, transparency/glass, LOD, lighting, repetition, and
task readability are `NOT_APPLICABLE` because this fixture has none of those
properties. A neutral diagnostic view therefore cannot self-certify a visible
quality that it does not expose.

## Deliberate fail portfolio

The second command creates independent, actual Genesis adversarial scenes. All
five results are recorded as `FAIL`; these are renderer-capability tests, not
failures of the P1/P2 fixture.

| Defect | Criterion and pass | Original-detail observation |
| --- | --- | --- |
| inverted normals | `NORMALS_TOPOLOGY`, normal | An outward Genesis box is shown beside a reverse-wound Genesis mesh. Their opposing normal colours make the winding defect inspectable. |
| floating geometry | `INTERSECTIONS_FLOATING`, shaded | The red 1 m box is visibly suspended 1.50 m above a ground plane, with a separated shadow. |
| intersecting geometry | `INTERSECTIONS_FLOATING`, shaded | The red and blue 1 m boxes overlap by 0.30 m along X. |
| wrong scale | `PROPORTIONS_SCALE`, shaded | The 4 m gold box dominates the actual 1 m reference bar. |
| bad collision fit | `COLLISION_PROXY_FIT`, collision | The small red collidable proxy is visibly offset from and much smaller than the blue visual volume. |

Defect P3-DEF-001 was found during implementation: the first inverted-normal
image showed only the reverse-wound mesh, which did not give a reviewer a
visible baseline. It was resolved before this v3 portfolio by rendering the
adjacent outward-normal Genesis-box reference in the same normal pass. The
renamed `bad-collision-fit-collision.png` also now matches its collision-pass
header and manifest, removing the earlier shaded-name ambiguity.

## Validation

```bash
uv run --locked pytest tests/general/simulation/test_model_review_debug_only.py \
  tests/general/simulation/test_environment_visual_review_records.py \
  tests/genesis/runtime/test_runtime_review_contract.py \
  tests/genesis/runtime/test_runtime_review.py \
  tests/genesis/runtime/test_runtime_review_defects.py -q
just render-m8-runtime-review p1-fixture /tmp/m8-p3-runtime-review-v5-20260714
just render-m8-runtime-review-defects /tmp/m8-p3-defect-portfolio-20260714-v3
just check
```

The first command passed 11 tests. `just check` is required again immediately
before committing. P3 remains unaccepted until an independent reviewer reruns
the commands, opens every required current raster at original detail, and
updates the tracker after the implementation is merged.
