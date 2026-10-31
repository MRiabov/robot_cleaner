# Scene decisions

Numbered decisions owned by the scene nested epic. The entry format is in
[the docs conventions](../../docs-conventions.md#decisions).

### 01. Scenes are built from generated families and imported assets

**Decided:** a scene is a tree of generated families (house, window assembly,
garden) that own their parts, plus imported assets that the tree holds as
opaque single nodes. A scene object collides only when the robot, the task, or a
fault or recovery envelope can reach it; that is the scene object's
[interaction role](../../glossary.md#interaction-role), and anything wholly
outside that reach is `KINEMATIC_VISUAL`, not merely something policy should
avoid. A validated scene exports once, in semantic id order, to a generated
OpenUSD stage and a sidecar that maps each semantic id to its root prim. Nobody
edits the OpenUSD stage by hand, and nothing reads it back as the source of
truth.

**Why:** generated families keep the house, terrain, paths, and gardens
coherent, and a new imported asset is data rather than a class with its own
bounds code. A feature ADR is specific to its modelling feature; this entry owns
the composition that the features share.

**Rejected:** a flat scene-object list; a universal scene graph; OpenUSD as the
editable source.

2026-07-12

### 02. Composition derives bounds centrally and refuses public CSG

**Decided:** every part compiles into one of four shapes: the scene's single
height field, an oriented primitive, an extruded polygon, or a mesh instance.
Bounds and spatial indexes are computed from the compiled shapes, never
authored. Geometry code branches on which shape it has, not on what the scene
object means. A connection that has to line up, such as a path meeting a gate,
references a named anchor instead of a copied coordinate.

**Why:** a bounded shape set keeps collision, bounds, and rendering derivable
from one compilation. A per-component CSG tree would make the same geometry
depend on the order of operations, which the review and the physics builder
would then have to reproduce.

**Rejected:** public CSG or B-rep per component; authored bounds; per-entity
geometry code that branches on semantics.

2026-07-12, split from entry 01 on 2026-10-31

## Open questions

None.

## Resolved questions

- Does [01](#01-scenes-are-built-from-generated-families-and-imported-assets)
  still earn its place at epic level, or is it the feature list with a
  justification attached? *Answered (owner, 2026-10-31):* it earns its place.
  A feature ADR is specific to its modelling feature; the epic entry owns the
  composition those features share.
- Are the centrally derived bounds and the refusal of generic CSG consequences
  of the composition approach or separate decisions? *Answered (owner,
  2026-10-31):* separate. They are
  [02](#02-composition-derives-bounds-centrally-and-refuses-public-csg), split
  out of 01.
