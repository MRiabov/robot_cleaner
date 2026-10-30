# M8 O3 Doors And Base Window Acceptance Completion

Status: In progress
Owner: Maksym Riabov
Branch: `feature/m8-o3-openings`
Base: `origin/main`

## Outcome

The current residential generator emits coherent doors and rectangular window
assemblies whose apertures, frames, panes, reveals, sills, thresholds,
rectangular bays, porches, ownership, cleaning geometry, and approach intent are
machine-verifiable and visibly inspectable through the actual Genesis runtime
path. This implementation prepares O3 for a later independent acceptance pass;
it does not mark O2 or O3 accepted.

Ordinary Irish-profile windows use a weighted subdivision grammar rather than
equal-only grids. The portfolio includes mirrored 68/32 full-height vertical
splits, three-light groups, wide picture panes with narrow sidelights,
four-light groups, two-part sash proportions, toplights over paired lower
lights, two-over-two and three-row assemblies. The same compiler accepts
arbitrary positive bounded row/column weights.

Door leaves now use the same assembly principle instead of placing decorative
glass over one opaque timber cuboid. The fixed review portfolio contains a
paired-upper-light entrance door, a broad full-light rear garden door and an
asymmetric narrow-light side door. Glazed rear-extension doors reuse the
full-light profile in either paired French-door or two-track sliding-patio
arrangements, depending on the reference family. Solid rails, stiles and panels
partition around the glass; there is no opaque leaf surface behind any glazing
rectangle.

## Source Requirements

- Product requirements: `ENV-001`, `ENV-002`, `ENV-006`, `ENV-008`, `ENV-010`
  in [the PRD](../../product/prd.md).
- Implementation milestone: O3 in the
  [M8 implementation tracker](m8-implementation-tracker.md).
- Owning architecture: Milestone 8 scene generation and task truth in the
  [simulation architecture](../../software/simulation/architecture.md).
- Related decision:
  [scene ADR 01](../../simulation/scene/ADR.md#01-scenes-compose-from-aggregates-region-trees-and-asset-leaves).

## Dependencies

- The accepted O1 runtime geometry and terrain contracts on `origin/main`.
- The accepted O2 integrated structural review v9 and its merged structural
  implementation.
- The merged O3 base implementation from PR #75.

## In Scope

- Audit and repair the merged door and rectangular-window implementation.
- Emit exact rectangular pane-local boundaries, site transforms, outward
  normals, approach vectors, facade/window ownership, stable IDs, and explicit
  cleanability state.
- Emit off-centre mullions and unequal pane widths from weighted subdivision
  data, including mirrored narrow opening-light proportions.
- Emit multiple door-leaf profiles whose solid and glazed regions are separate,
  non-overlapping geometry, including glazed rear-extension access.
- Compose door profiles independently from opening arrangements so one hinged
  leaf, paired French leaves and sliding patio panels retain distinct geometry.
- Derive target selection and approach poses from that compiled pane truth.
- Fail closed for missing, duplicate, displaced, reversed, ownerless,
  intersecting, or incompletely partitioned O3 assemblies.
- Add deliberate rectangular-bay and porch/canopy coverage to the O3 review
  portfolio.
- Produce and inspect fresh actual-Genesis shaded, semantic, collision, normal,
  and edge evidence at deterministic seeds.

## Out Of Scope

- O4 non-rectangular, angled, bow/oriel, conservatory, decorative-grid, and
  open-state behavior. Irish openable windows must use side-hung sections
  within the framed assembly, not move the complete window assembly as one
  leaf.
- O5 paths, gates, stairs, and route qualification beyond retaining the named
  threshold/approach interfaces O5 will consume.
- Model-backed perception, reachability, or policy qualification.
- Changing O2 acceptance state or claiming independent O3 acceptance.

## Contracts And Invariants

- The site frame is the right-handed `site.local` metre frame.
- Every cleanable rectangular pane has one exact local boundary and one rigid
  transform into `site.local`; its outward normal and approach vector are
  finite, unit length, parallel, and point away from the owning facade.
- Pane truth names one existing pane, one existing window assembly, and one
  existing facade. A pane cannot be selected from tags or the legacy
  `reachable` field alone.
- The union of pane and physical frame/member rectangles closes the declared
  clear opening within tolerance and panes do not overlap frames or solid wall.
- Unequal subdivisions derive pane spans and mullion positions from the same
  positive weights; no equal-cell assumption or visual-only fake bar is used.
- Door thresholds touch their owning doors and expose a stable anchor for O5.
- Door glazing retains its stable first-pane identifier and non-target state;
  transparent rendering must reveal the scene behind it rather than an opaque
  backing slab authored as the complete leaf.
- Invalid ownership, geometry, normals, joins, and partitions fail before
  Genesis materialization with stable structured reasons.
- Review previews are fast visual evidence only; collision/contact/support and
  policy claims require their owning tests.

## Acceptance Scenarios

### Nominal integrated house

- Given a fixed O3 seed/profile with ordinary windows, a rectangular bay, and
  a porch,
- when the neutral scene, OpenUSD stage, and Genesis review portfolio are
  generated,
- then at least two windows and four cleanable panes have complete pane truth,
  the door/threshold and facade/window joins validate, and every required form
  is visible at correct scale in the named close-ups.

### Unequal Irish vertical subdivision

- Given an ordinary Irish-profile left/right window pair,
- when its frame/pane graph is compiled,
- then each opening has one full-height wide light and one full-height narrow
  light in a 68/32 split, the mullion is physically off-centre, and the narrow
  side is mirrored across the pair without gaps or overlaps.

### Reference-derived rectangular variety

- Given the checked-in Dublin and Tralee frontage families,
- when a multi-window Irish profile is compiled,
- then its stable openings deliberately select multiple closed rectangular
  topologies: unequal two-light, picture-with-sidelights, three/four-light,
  sash, toplight and regular crossed-grid forms rather than repeating one
  equal-cell template across the facade.

### Invalid pane ownership or partition

- Given a valid generated house,
- when a pane loses its window/facade owner, its transform/normal is reversed,
  or its boundary is displaced into a frame or solid wall,
- then scene validation rejects it with a stable O3 reason before export or
  Genesis materialization.

### Door profile variety and transparent sightlines

- Given one ordinary Irish house with front, rear and side access plus a glazed
  rear extension,
- when its door leaves are compiled,
- then the scene contains paired-upper-light, full-light and narrow-side-light
  profiles, and no opaque door-leaf member overlaps a glazing rectangle in the
  leaf plane.
- and ordinary and multi-glazed rear-extension families respectively expose
  paired French and two-track sliding-patio arrangements rather than stretching
  one leaf to fill every opening.

## Model And Data Work

Not applicable. This batch supplies deterministic environment geometry and
task-source truth; it does not claim a model-backed capability.

## Required Verification

```bash
just check
```

Additional verification:

- Focused general O3 contract, export, and review-manifest tests.
- The lifecycle AST boundary gate.
- The O3 Genesis review test and `just render-m8-o3-doors-windows` when local
  Genesis execution is available.

## Demonstration Or Evaluation Artifacts

A hash-bound manifest records the generator, scene, stage/sidecar, runtime
mapping, camera, pass, and image digests for the fixed O3 portfolio. The
implementer opens every required image at original resolution and records the
visual verdict separately from the later independent acceptance verdict.

Door-profile follow-up review — 2026-07-18:

- source revision: `f4d45ad3dd4435b043867dd3ccceaad0d2a2cc86`;
- dispatcher run: `20260718T081303Z-8668fa14`, remote Lightning CPU slot 0,
  57.12 seconds total and 31.91 seconds in the render recipe;
- artifact: `artifacts/milestone-8/o3-door-profile-transparency`, containing
  101 digest-bound images and 320 runtime mappings;
- preview mode: `FAST_KINEMATIC_VISUAL`;
- inspected at original detail: front, rear, side and rear-extension door
  shaded views plus applicable edge, semantic and collision diagnostics; and
- visual verdict: `PASS` for distinct profile form, attachment, closed leaf
  partitions and absence of an opaque coplanar backing member. Actual alpha
  blending from the separate `feature/m8-environment-textures` branch is
  `NOT_EVALUATED` by this independent-main review. Collision colours remain
  semantic diagnostics and do not prove contact or dynamics.

Door-arrangement follow-up review — 2026-07-18:

- source revision: `0eef6e90db9a472841cd19b6e2a9d0a850bc665e`;
- French-pair dispatcher run: `20260718T083406Z-c76cab8e`, remote Lightning
  CPU slot 1, 58.26 seconds total and 36.69 seconds in the render recipe;
- French-pair artifact: `artifacts/milestone-8/o3-door-arrangements-french-v2`,
  4,970,562 bytes;
- sliding-patio dispatcher run: `20260718T083406Z-92a725ec`, remote Lightning
  CPU slot 0, 106.96 seconds total and 92.36 seconds in the render recipe;
- sliding-patio artifact:
  `artifacts/milestone-8/o3-door-arrangements-sliding-v2`, 4,235,740 bytes;
- preview mode: `FAST_KINEMATIC_VISUAL`;
- inspected at original detail: both extension-join close-up shaded and edge
  views, plus the sliding-patio rear shaded view; and
- visual verdict: `PASS` for separately framed French leaves with paired
  handles and for overlapping patio panels with a single sliding handle on
  distinct inner/outer tracks. Actual glass alpha blending remains
  `NOT_EVALUATED` on this independent-main branch. These renders establish
  geometry and attachment only, not operability, contact or dynamics.

## Documentation Impact

- This task records implementation evidence in a new O3 visual-review document.
- The M8 tracker remains authoritative and unchanged until a fresh independent
  reviewer evaluates the merged revision.

## Open Decisions And Escalation Points

- If rectangular-bay ownership cannot be separated from the currently merged
  O4 angled/bow geometry without changing the accepted aggregate contract,
  retain the narrowest compatible form and document the remaining O4 boundary.
- Any proposed change to target eligibility, the O5 route requirement, or an
  O2 acceptance criterion returns to the owning product/tracker decision.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes at the final revision.
- [x] Required demonstration evidence is reproducible and inspected.
- [x] Structured faults and rejection reasons are used.
- [x] Canonical documentation remains accurate.
- [x] No unrelated O4/O5 or P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
