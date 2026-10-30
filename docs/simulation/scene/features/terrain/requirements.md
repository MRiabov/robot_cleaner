# Terrain requirements

## Outcome

Every scene has exactly one ground description that is both what the backend
collides with and what the robot reasons about: one height map, one ground
entity, and a recorded road-to-house-pad relationship that the rest of the
scene is built on.

## Requirements

| Requirement | Anchored in |
| --- | --- |
| A scene has exactly one terrain height map and exactly one ground entity spanning the declared footprint. Every ordinary single-valued elevation of the road, the property owner's lot, and the neighbouring ground is a sample or a region of that map. | `ENV-013` |
| A separate per-region ground body, ground plane, or supporting box is refused, including one hidden under a rendered material. | `ENV-013` |
| The default frontage records `road_height = base_height` and `house_pad_height = base_height + signed_house_offset`, with the offset sampled from a zero-centred truncated normal of `sigma = 0.5 m` bounded to `[-1.5 m, +1.5 m]`, and the two datums blended by the quintic smoothstep `s(t) = 6t^5 - 15t^4 + 10t^3`. | `ENV-013` |
| A requested frontage grade between `-30` and `+30` degrees is recorded, and the realised house-to-road difference never exceeds `1.5 m`. A steeper grade uses a shorter run or a structural transition. | `ENV-013`, `ENV-005` |
| The transition is recorded by name: `level` at zero, `continuous-slope` to `3` degrees, `slope-steps-landing` to `15` degrees, and `terraces-retaining-stairs` above that. | `ENV-005` |
| Relief is seeded and material-specific: grass, gravel, dirt, and hard ground do not share one noise field, and the recorded relief follows the difficulty setting. | `ENV-013` |
| The map answers height, normal, slope, cross-slope, roughness, ownership, confidence, and support suitability at wheel and outrigger scale. A material label alone never authorises ground support. | `ENV-007` |
| Kerbs, drains, retaining faces, steps, and stairs are explicit joined geometry. A form that cannot be single-valued in a height field is joined or refused; it never becomes a false ramp or a flat patch. | `ENV-013` |
| The manifest records the height-map digest, the requested grade, the realised macro and local grade, the cross-slope, and the elevation cap as separate fields. | `ENV-008` |
| Soft ground stays a semantic label on rigid ground until a measured comparison changes a support or stability decision ([02](ADR.md#02-soft-ground-stays-a-semantic-label-on-rigid-terrain)). | — |

## Acceptance

### The road and the house pad agree with the manifest

- Given a fixed seed and a profile with a non-zero frontage grade,
- when the scene is generated, exported, and loaded,
- then the manifest holds one height-map digest, the realised road and house-pad
  heights match the recorded datums within the recorded tolerance, and the
  backend holds one ground entity covering the declared footprint.

### A second ground body is refused

- Given a valid scene,
- when a mutation adds a ground plane, a per-region terrain body, or a
  supporting box under a drive,
- then validation refuses the scene with the duplicate support named, before
  export and before any backend call.

### A drain below the grid is refused rather than smoothed

- Given a split level with a deep drain or a retaining face narrower than the
  terrain grid,
- when the scene is compiled,
- then the feature becomes explicit joined geometry or is refused with a stable
  reason; it never becomes a traversable flat patch.

### Grade changes a support decision

- Given two scenes that differ only in frontage grade,
- when spawn support and mast-stabiliser checks run,
- then at least one support or stability answer differs, and the recorded
  realised grade explains the difference.

## Out of scope

- Calibrated soil mechanics, bearing capacity, mud, puddles, or water flow.
- A deformable turf or soft-body ground.
- Physical terrain calibration against a surveyed property.
