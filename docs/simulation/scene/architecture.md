# Scene architecture

## Context

The scene nested epic turns one seed into one residential setting that a
simulator backend, a renderer, a reviewer, and the later policy can all read.
It is placed inside `simulation/` because a scene only exists to be simulated,
and it sits below the simulator-backend edge because nothing here imports a
simulator API.

Six code areas carry it:

| Area | Path | Role |
| --- | --- | --- |
| neutral scene description | `src/robot_cleaner/simulation/scene/` | the published description: materials, the scene manifest, pane surfaces, queries |
| shared geometry | `src/robot_cleaner/shared/geometry/primitives/` | the primitives every epic composes from |
| generator | `src/robot_cleaner/simulation/scene/infrastructure/` and `.../scene/features/` | profile selection, job site topology, terrain, structure, gardens, vegetation, assets, job specification |
| exporter | `src/robot_cleaner/simulation/infrastructure/openusd/` | scene manifest to OpenUSD stage and sidecar |
| validation and loading | `src/robot_cleaner/simulation/scene/infrastructure/scene_factory.py` and the backend package | verifies the three scene artifacts, then builds the scene and returns the semantic-to-runtime mapping |
| review | `src/robot_cleaner/simulation/scene/infrastructure/review/` | the renderer-neutral review contracts and the offline review passes bound to a digest |

`src/robot_cleaner/simulation/scene/` is published rather than internal:
evaluation, the policy qualification runner, and the generator all read
`ResidentialSceneSpec`, so the scene description has one owner and one shape.

The simulator backend builds physics from the scene manifest, not from the
OpenUSD stage
([simulation ADR 07](../ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).
The OpenUSD stage is the interchange format a renderer, a review run, or another
tool loads
([simulation ADR 04](../ADR.md#04-openusd-stays-as-the-scene-interchange-format)).
The two derivations are compared by a bounds check per semantic id, so a review
image that differs from the simulated geometry is a defect in the review image.

The bounded neighbourhood context is a section of this document, not a feature:
it composes the same exterior grammar at a reduced level of detail and adds no
content family of its own.

## Flow

1. **The manifest.** Seed, profile, generator revision, asset catalogue
   revision, terrain selection, simulator backend revision, sensor rig, robot
   revision, and job revision. An omission resolves to the recorded default and
   the resolved value is written into the manifest.
2. **Job site topology.** Settlement family, lot, setback, drive variant,
   street widths, and the reference-family constraints that stop one observed
   frontage from re-rolling an unrelated driveway or opening pattern.
3. **Terrain.** One height map for the whole setting, with the frontage datums,
   the realised grade, and per-material relief.
4. **Structure.** House shell, levels, roof, gables, drainage, extensions, and
   the visible neighbouring shells.
5. **Openings and glazing.** Apertures, frames, reveals, sills, doors, bays,
   pane subdivision, operating sections, and one pane surface per pane.
6. **Gardens and contents.** Front garden, backyard, vegetation, imported
   assets, and the interior dress behind the glass.
7. **Neighbourhood context.** One bounded row of neighbouring properties, the
   continued street, and the street furniture, all outside the task region.
8. **Composition.** Aggregate ownership, the joins that must actually touch,
   centrally derived bounds, and the spatial index.
9. **Validation.** Every rule that can refuse a scene runs here, before export
   and before any backend call.
10. **The job specification.** Pane targets, the expected-manual and
    out-of-scope window pane classes, spawn candidates, routes, cleaning bases,
    the protected set, the water mode, and any scheduled change at the job site.
    The classes are scene intent, and the specification carries no reachability
    flag; the policy decides whether a target window face is workable from the
    estimated map.
11. **Export.** One self-contained OpenUSD stage and one sidecar mapping each
    created semantic id to its root prim, written in semantic id order.
12. **Loading.** The scene artifacts are verified against the manifest and the
    recorded revisions, then the backend builds the scene from the specification
    and returns a semantic-to-entity mapping.
13. **Review.** Real cameras render the created geometry; a fresh reader writes
    the verdicts.

### Composition

The scene is a tree of generated families plus imported assets, which the tree
holds as opaque single nodes
([scene ADR 01](ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets)).
Every part compiles into one of four shapes: the one height field, an oriented
primitive, an extruded polygon or prism, or a mesh instance
([scene ADR 02](ADR.md#02-composition-derives-bounds-centrally-and-refuses-public-csg)).
Geometry code branches on the shape it has, never on what the scene object
means.

A scene object declares whether it is a region of the one height field, and
every consumer reads that declaration instead of an id list in an exporter. A
join names both sides, and a connection that has to line up references the
anchor rather than a copied coordinate. A scene object collides only when the
robot, the task, or a fault or recovery envelope can reach it; that is its
interaction role, and anything wholly outside the reach is `KINEMATIC_VISUAL`
rather than something the policy is asked to avoid. The role follows the
geometry, so a scene object that touches the task region is collidable even when
the scene would look better without it.

A semantic id says which thing it is, never where it sits or which entity the
backend created. Bounds, occupancy, and spatial indexes derive centrally from
the compiled geometry.

### The manifest and the three scene artifacts

The manifest is the typed request: seed, profile, revisions, terrain, camera and
render budgets. The three scene artifacts are the manifest, the OpenUSD stage,
and the OpenUSD stage sidecar, each referenced by location and exact content
hash. The OpenUSD stage is self-contained, so a scene is one OpenUSD stage
rather than an OpenUSD stage plus an asset list.

### Validation and loading

Loading checks the manifest, OpenUSD stage, sidecar, and revisions, and refuses
a mismatch instead of repairing it or falling back. It then builds the validated
scene in the backend from the specification, creates exactly one ground entity
from the height map, and returns the mapping the runtime and the episode trace
both use. Missing or extra prims, a stale reference, an unsupported feature, a
sidecar that disagrees, or a transform, bound, material, visibility, identity,
or interaction-role mismatch is refused before the policy sees the scene.

### Neighbourhood context

One bounded row topology, never a recursive neighbourhood: five independently
seeded neighbours on each side of the property owner's lot, and either a public
green or one further row opposite. Each neighbour derives a child seed from the
scene seed and its property id, so the row stays coherent with the settlement
family. Context keeps the recognisable exterior shell, a simple lot and drive,
and the vegetation or parked vehicle the street section needs. It drops
interiors, cleaning detail, and dense clutter. Every retained pane is
non-target glazing, every retained scene object is `KINEMATIC_VISUAL`, and the
row shares one ground datum, so variation changes building height rather than
creating per-house ground offsets.

## Failure behaviour

Generation and validation refuse a scene with a stable reason code and no
partial result. The reasons include a pane outside the elevation that owns it,
a floating or embedded scene object, an incoherent join, a scene object leaving
its lot (`LOT_CONTEXT_ESCAPE`), a reachable scene object marked visual-only
(`VISUAL_ROLE_INTERSECTION`), an invalid garden placement, an invalid access
plan, an invalid vegetation assembly, and an invalid interior background.

Loading refuses with its own codes: a manifest that does not match, an OpenUSD
stage or its inventory that does not match, a sidecar that does not match, an
unsupported revision, and an unknown or incompatible spawn candidate.

Nothing is repaired: a missing member is not replaced by a simpler one, a
shallow grade is not flattened into a ramp, an unsupported window form is not
reduced to a rectangle, and a failed unit of a corpus stays at its ordinal in
the report. A scene that cannot be validated is never presented to the policy as
valid.

A review is of created geometry. A diagram, a projected bound, a floor plan, or
a separately drawn illustration is a diagnostic, never a review result
(`ENV-010`). A verdict is bound to the digest of the geometry it judged, so a
change to a relevant content or renderer revision changes that digest and the
earlier verdict no longer applies to the scene in front of the reader
([general ADR 04](../../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).
Each scene-object family and the final portfolio need a second reader.
