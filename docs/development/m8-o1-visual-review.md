# M8 O1 Terrain Visual Review

This is a defect record for the in-progress O1 terrain/street-base batch. It
does not accept O1 or change the delivery tracker.

## Current 30-Degree Review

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

Opened at original detail:

- `road-facing-grade-elevation-{shaded,semantic-id}.png`;
- `side-grade-elevation-{shaded,collision}.png`; and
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
| `71c6e66d` | The actual road-facing and side-elevation renders now expose a central non-drivable stair, two retained terrace sides, a level lower apron, and a raised house pad. The O1 base-only scene remains deliberately sparse because the O2 shell is not part of O1. | Keep this review pending until all seven fixed terrain families and all three grade cases have fresh complete portfolios and an independent reviewer evaluates the revised digest. | Pending; not accepted. |

The incomplete `/tmp/m8-o1-terrain-cases-v1-20260714` portfolio was terminated
before completion and is not evidence. Render success, this record, manifest
digests, and semantic colours do not substitute for the required independent
visual acceptance.
