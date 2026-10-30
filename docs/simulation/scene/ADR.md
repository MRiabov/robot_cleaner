# Scene decisions

Numbered decisions owned by the scene nested epic. The entry format is in
[the docs conventions](../../docs-conventions.md#decisions).

### 01. Scenes are built from generated families and imported assets

**Decided:** a scene is a tree of generated families (house, window assembly,
garden) that own their parts, plus imported assets that are opaque leaves.
Every part compiles into one of four shapes: the scene's single height field,
an oriented primitive, an extruded polygon, or a mesh instance. Each scene has
exactly one height field, and ground regions are regions of it. Bounds and
spatial indexes are computed from the compiled shapes, never authored. Geometry
code branches on which shape it has, not on what the scene object means. A
connection that has to line up, such as a path meeting a gate, references a
named anchor instead of a copied coordinate. A scene object collides only when
the robot, the task, or a fault or recovery envelope can reach it; that is the
scene object's [interaction role](../../glossary.md#interaction-role), and
anything wholly outside that reach is `KINEMATIC_VISUAL`, not merely something
policy should avoid. A validated scene exports once, in semantic id order, to a
generated OpenUSD stage and a sidecar that maps each semantic id to its root
prim. Nobody edits the OpenUSD stage by hand, and nothing reads it back as the
source of truth.

**Why:** generated families keep the house, terrain, paths, and gardens
coherent, and a new imported asset is data rather than a class with its own
bounds code.

**Rejected:** a flat scene-object list; a universal scene graph; public CSG or
B-rep per component; OpenUSD as the editable source.

2026-07-12

## Open questions

- [01](#01-scenes-are-built-from-generated-families-and-imported-assets) is now
  restated by ten feature ADRs. Does it still earn its place at epic level, or
  is it the feature list with a justification attached?
- [01](#01-scenes-are-built-from-generated-families-and-imported-assets) also
  fixes centrally derived bounds and refuses generic CSG. Are those consequences
  of the composition approach or separate decisions?
