# M8 Custom-Order Geometry Correction Log

Status: implementation record only; **not accepted M8 evidence**

Branch: `feature/m8-complex-windows` (PR #76)

This record captures user-directed corrections made while reviewing real Genesis
renders. It does not change the acceptance state in the
[M8 tracker](tasks/m8-implementation-tracker.md). A batch may be accepted only
after the implementation and its evidence are merged and independently reviewed.

## Earlier user-directed M8 decisions retained by this work

These decisions remain binding for subsequent batches. This record does not
retroactively certify their earlier implementation or evidence.

- Visual acceptance uses actual Genesis cameras rendering the OpenUSD stage
  loaded by the simulator. Schematic PNG/SVG-like bounds projections are debug
  aids only and cannot accept geometry, materials, UVs, lighting, collision,
  LOD, or scene quality.
- Every materially changed assembly requires original-detail runtime review:
  shaded, edge, normal, semantic, collision, and the required whole-site and
  close-up cameras. A changed scene digest invalidates its earlier review.
- Generated/runtime asset data must live under repository `data/` paths rather
  than hidden user cache locations, so it can be located and removed by the
  owner. Credentials and downloaded weights remain uncommitted.
- Texture work must use realistic materials with metric UV scale. In particular,
  grass texture repetition must be reduced rather than represented as an
  oversized image pattern.
- Cars and other imported assets use the documented normalized OpenUSD runtime
  path, with the documented decimation/collision review. A render is not proof
  of correct orientation, LOD, or collision alignment.
- The residential generator is a compositional grammar, not a single reference
  building. A named frontage/reference selects constrained component parameters;
  it must not justify panes, bays, conservatories, or other geometry layered
  onto a building that does not structurally own them.

## Corrections implemented in components

The following changes belong to the simulator-neutral residential compilers,
not to a drawing or review-image script:

- The Tralee multi-glazed bungalow is widened and uses independent
  aperture-aware wall openings instead of a bay used to simulate additional
  windows.
- Front facades select aperture capacity from shell width. A wide two-storey
  form produces three ground-floor and three upper-floor front windows; its
  rear elevation produces the corresponding three-by-two layout.
- The window compiler retains actual frames, panes, reveals, sills, lintels,
  mullions, and transoms. Selected apertures add visible physical four-light or
  three-row grid members for reviewable variation.
- Normal box-bay output no longer includes simultaneously overlaid/open
  casement states or a motion-envelope mesh. The cleaning-head diagnostic is a
  separate review-only scene when a bay exists.
- The conservatory now has a ground-supported foundation, exterior base rail,
  outer glazed elevation, side glazing, roof panes, posts, and mullions. It is
  closed and grounded as compiled scene geometry.
- The conventional wide villa no longer receives the projected bay/oriel
  branch. Those forms remain isolated to their owning urban/glazed-bay forms,
  rather than covering ordinary facade apertures.
- `rear.extension` is now an aggregate root with a foundation, entrance-local
  `front-left` and `front-right` walls, a `garden-facing` wall, roof, gutter,
  and downpipe. Its house-facing interface is a merged attachment rather than
  a duplicate wall.
- The extension front edge derives from the house rear structural boundary.
  The conservatory consumes the named extension rear boundary rather than a
  house-relative placement offset.
- A boundary wall that is within 0.5 m of an extension side, overlaps its run,
  and reaches its wall height is a shared boundary. The compiler omits the
  duplicate extension side wall and emits a structural boundary-join member so
  the connection has no air gap or double wall.

## Rendering and review changes

`simulation/genesis/environment/review/complex_glazing.py` renders the same
compiled OpenUSD/Genesis geometry; it does not author house geometry. Review
cameras are now conditional on the forms actually emitted by a grammar branch.
This permits a conventional house, a conservatory case, and a projected-glazing
case to have different valid review portfolios without inventing absent
components.

The OpenUSD O4 exporter likewise exports the forms present in the compiled
scene rather than demanding conservatory/gable geometry in every profile.

Full-resolution Genesis review portfolios were generated and visually opened
for the widened Tralee conservatory branch. They confirmed separate front
apertures, a grounded closed conservatory, and explicit extension side-wall
geometry. They are development review artifacts only; they must be regenerated
from the final merged geometry digest for acceptance.

## Current limitations and required follow-up

- The extension now exposes a per-wall aperture grammar with arbitrary window
  count, local X/Y placement, size, sill, rows/columns, and explicit wall-only
  configuration. It still needs a dedicated multi-window visual review fixture
  before that capability can be accepted.
- The current fixed development scenes do not contain a boundary wall within
  the 0.5 m merge threshold. The merge path is implemented but still needs a
  dedicated generated fixture, real Genesis render, and adversarial tests for
  merge/no-merge thresholds.
- Neutral-material renders inspect topology and geometry only. They do not
  accept final texture, UV, lighting, or material quality.
- No M8 batch status, tracker checkbox, or visual-acceptance verdict has been
  changed by this record.

## Verification run on this branch

```text
uv run --locked basedpyright src/robot_cleaner/policy/residential_architecture.py \
  src/robot_cleaner/policy/procedural_environment.py
uv run --locked pytest -n 0 tests/environment_generation/test_complex_glazing.py -q
```

The most recent focused run passed with eight tests. Repository-wide `just
check`, the complete Genesis review suite, regenerated evidence manifests, and
an independent visual review remain required before merge/acceptance.
