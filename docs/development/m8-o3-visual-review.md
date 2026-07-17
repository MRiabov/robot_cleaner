# M8 O3 Door And Rectangular-Window Review

Status: implementation evidence only. O3 remains unaccepted until this branch
is merged and a fresh reviewer independently inspects the current artifacts and
records a criterion-by-criterion verdict in the delivery tracker.

## Current Implementation Portfolio

The final local implementation portfolio was generated at
`/tmp/m8-o3-review-v7-20260717` from the merged O1/O2 acceptance base with:

```bash
just render-m8-o3-doors-windows 701 dublin-zero-setback-bay /tmp/m8-o3-review-v7-20260717
```

The fixed scene has scene-spec digest
`f0c901f409375e160b47112e4f673bee51e66e15122e4e2d7fb2e25070af7954`,
stage-inventory digest
`972b37d0d59863367688e5c5803258e0da83e04ddf16ebba64f1fb369aab3dda`,
and sidecar-inventory digest
`af4cd597f296281d127d01746733452db3e256e0726623a5fe0b0df578d3d0be`.
Its manifest binds 20 camera views across shaded, semantic-ID, collision,
normal, and edge passes, plus the canonical overview and their image digests.
The actual Genesis render completed in 27.15 seconds with peak RSS of
892,820 KiB on the implementation host.

The manifest remains `PENDING_VISUAL_INSPECTION` by design: generated evidence
cannot accept itself. Its `FAST_KINEMATIC_VISUAL` claim boundary covers
geometry, transforms, materials, visibility, composition, and camera framing
only. Collision colours are semantic diagnostics; collision response, contact,
support, stability, cleaning motion, and policy behaviour are not evaluated.

## Implementer Inspection

The implementer inspected all five original-resolution contact sheets, which
retain every 960 x 720 frame without downsampling. The inspection covered all
100 camera/pass combinations and the canonical overview. Observed result:

- front, rear, and east-side doors have visible leaves, glazed sections,
  frames, thresholds, and surrounding wall context;
- ordinary front windows have physically separated rectangular panes, frame
  members, reveals, and projecting sills rather than overlapping pane slabs;
- the front box bay has two distinct front panes, perpendicular side glazing,
  perimeter and return framing, sill, roof cap, and a thin support slab;
- the bay support slab ends at the same outer facade plane as the rest of the
  front wall, while the masonry below the projected bay remains continuous;
- porch columns and canopy are attached, visible together, and do not obscure
  the front-door assembly in its dedicated close-up;
- the rear-door close-up is deliberately framed from within the visual-only
  rear-extension volume because the extension otherwise occludes that door;
  the resulting shaded, semantic-ID, normal, and edge views expose the complete
  aperture; and
- no detached frame, missing pane, displaced threshold, full-height projected
  bay box, or unexplained opening overlap was found in the final portfolio.

## Review Corrections

Two user corrections are binding on this implementation and subsequent O4
work:

1. Irish openable windows must be represented as side-hung openable sections
   within a larger framed assembly. The whole window assembly must not rotate
   or translate as one opening leaf. O3 renders closed, sectioned rectangular
   assemblies and makes no operability claim. Its manifest therefore records
   `NOT_EVALUATED_O4_SIDE_HUNG_SECTIONS_REQUIRED`; open-state geometry remains
   an O4 responsibility.
2. Unframed, misaligned angled bay-side panes read as additional open casement
   leaves laid over an intact flat window. The O3 bay is a closed rectangular
   box bay: its perpendicular side panes substitute for the side faces of the
   projection and are bounded by explicit rear, top, and bottom members plus
   the shared front jamb. O4 open states must instead replace the corresponding
   closed pane cell and expose a real aperture; adding an open leaf over a
   retained closed pane is invalid.
3. The first bay-support attempt extended a full-height box with the projected
   window. That made the wall construction relative to the bay projection.
   The final geometry instead uses a 120 mm thin support slab whose rear edge
   terminates at the common outer masonry plane. A regression test binds that
   edge directly to the emitted front-facade bounds and checks that the slab top
   meets the pane base.

Earlier local portfolios are superseded. The first close-up cameras were too
tight, and the first rear-door camera did not expose the door behind the rear
extension. Subsequent camera revisions derive targets from emitted assembly
bounds and facade normals. The v7 portfolio is the only implementation evidence
described by this review.

## Machine Evidence

The O3 scene contract now emits exact pane-local boundaries, rigid site
transforms, owning facade/window identifiers, outward normals, approach
vectors, and cleanability state. Target selection and two distinct approach
poses are derived from this compiled truth. Validation rejects missing,
duplicate, displaced, reversed, ownerless, intersecting, and incompletely
partitioned ordinary O3 panes before Genesis materialization.

Focused tests cover the exact pane partition, invalid ownership and geometry,
lossless stage/sidecar export, deliberate bay and porch inventory, facade-plane
bay support, and the hash-bound Genesis review manifest. The delivery tracker
remains unchanged: this implementer inspection prepares O3 for independent
review but does not accept O2 or O3.

Final local verification at this revision:

- `just check` passed;
- the lifecycle boundary reported exactly one `genesis.init()`, one
  `genesis.Scene(...)`, and one `Scene.build()`;
- 43 focused general O3, procedural-environment, data-supply, and qualification
  tests passed; and
- the focused Genesis review test passed in 24.35 seconds wall time with peak
  RSS of 892,740 KiB (the test body reported 19.83 seconds).
