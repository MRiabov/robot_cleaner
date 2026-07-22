# Agent Task: Preview The Admitted M9 Residential Source

Status: `[-]` In progress
Owner: Maksym Riabov
Branch: `feature/m9-load1-residential-materialization`

## Outcome

Provide a fast, reproducible Genesis review of the exact admitted O1--O6
development bundle without paying for or implying rigid-scene evidence. The
preview consumes the verified registration, its exact OpenUSD stage and
sidecar, the native terrain height field, and the admitted articulated robot
spawn. It does not export, repair, relocate, or substitute source geometry.

The scene is built once with collision disabled and requires every environment
entity and the robot to be a Genesis `KinematicEntity`. Five deterministic
camera views and a contact sheet are emitted with source, mapping, camera,
spawn, image, timing, and claim-boundary digests in `preview-manifest.json`.

## Scope And Claim Boundary

This is `FAST_VISUAL_ONLY` development evidence for geometry, transforms,
scale, materials, visibility, composition, admitted spawn placement, and
camera framing. Collision, contact, support, reset stability, dynamics,
navigation, sensor observations, and policy behavior are `NOT_EVALUATED`.
The preview therefore does not close `LOAD-1`, replace the controller-backed
rigid smoke, or accept M8/M9.

## Canonical Views

- `site-overview`: complete lot, house, front access, side access, and robot.
- `street-approach`: resolved robot, front garden, access gate, and façade.
- `front-facade`: complete front elevation and surrounding access geometry.
- `resolved-spawn`: unobstructed articulated robot at the admitted default
  spawn.
- `backyard`: rear elevation, extension, pergola, sheds, beds, and terrain.

## Visual Inspection — 2026-07-18

The initial camera revision exposed three framing defects: gate occlusion in
the street view, a clipped façade, and west-boundary occlusion of the robot
mast. Camera revision `m9-residential-canonical-cameras-v2` was rendered and
all six PNG files were inspected at original resolution. The final views keep
their intended subject in frame and show no missing or obviously displaced
admitted geometry. Flat procedural materials, hard shadows, and simplified
visual detail remain expected development-preview limitations.

The inspected rebased seed-0 run records 496 semantic bindings over 494 unique
environment `KinematicEntity` objects, one kinematic robot, zero rigid
entities, and collision disabled. The final cache-available run measured
1.95 seconds for `Scene.build()`, 1.30 seconds for all five renders, and
94.08 seconds total including Genesis initialization and materialization.

## Spawn Framing Correction — 2026-07-22

Camera revision `m9-residential-canonical-cameras-v4` moves the
`resolved-spawn` view to an elevated frontage-side oblique. The previous
outside-frontage view let a boundary wall hide the chassis, while the first
houseward replacement entered façade geometry for deeper spawns. Those images
are rejected as spawn-placement evidence. The replacement inspection
uses seed `3`, profile `dublin-reference-01`, whose `uneven-grass` family spans
`0.105 m` over the complete generated field and `0.060 m` across active-lot
probes. Its selected wheel supports span `0.035 m`; the terrain-aligned pose
retains at most `0.005 m` residual wheel gap. Preview revision
`m9-residential-admitted-preview-v6` also uses the O6 terrain-owned surface set
and terrain material texture: the entrance path remains visibly distinct but
is painted onto the one uneven `gs.morphs.Terrain`, never instantiated as a
duplicate slab. Raised-basement profiles remain valid separate cases, but their
compiled grade pads are not presented as representative natural-relief
screenshots.

## Reproduction And Verification

```bash
just prepare-m9-residential-source 0 dublin-raised-basement-terrace \
  artifacts/milestone-9/environment-source
just render-dispatch render-m9-residential-preview \
  artifacts/milestone-9/residential-preview \
  "artifacts/milestone-9/environment-source/environment-registration.json artifacts/milestone-9/residential-preview"
uv run --locked pytest -n 0 -q \
  tests/genesis/environment/test_residential_preview_contract.py
just check-genesis-lifecycle
just check
```

The development images remain untracked under
`artifacts/milestone-9/residential-preview/`. The implementation fails closed
if an admitted artifact changes, a nonzero actuator state would be silently
lost, RGB is unavailable, or any rigid entity enters this visual-only scene.
