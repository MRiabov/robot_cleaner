# Scene decisions

Numbered decisions owned by the scene nested epic. The entry format is in
[the docs conventions](../../docs-conventions.md#decisions).

### 0001. Scenes compose from aggregates, region trees, and asset leaves

**Decided:** a scene is a rooted ownership tree of procedural aggregates (house,
window assembly, garden), their typed structural and region nodes, and opaque
imported asset leaves, compiled to a small shared geometry vocabulary. The
vocabulary is one scene-wide height field, oriented primitives, extruded
polygons, and mesh instances. Each scene has exactly one height field; ground
regions are regions of it. Bounds and spatial indexes are derived from compiled
geometry, never authored, and geometry code dispatches on geometry form, never
on a semantic kind. Deliberate connections use named anchors. Collision follows
interaction role: an asset wholly outside the task interaction region is
`KINEMATIC_VISUAL`. The validated scene compiles one way, in semantic-id order,
to a generated OpenUSD stage plus a sidecar mapping each semantic id to one root
prim; the stage is never hand-edited or read back as scene truth.

**Why:** aggregates keep house, terrain, paths, and gardens coherent, and a new
asset is data, not a class with its own bounds code.

**Rejected:** a flat object list; a universal scene graph; public CSG or B-rep
per component; OpenUSD as the editable source.

2026-07-12
