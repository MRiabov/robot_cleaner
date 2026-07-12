# 0004: Compose Procedural Aggregates And Imported Asset Leaves

Status: Proposed
Date: 2026-07-12
Owner: Maksym Riabov
Related requirements: Software implementation plan, Milestone 8
Related architecture: [Simulation architecture](../software/simulation/architecture.md)
Related pull requests: #22

## Context

M8 must compose houses, window assemblies, front/side/rear gardens, terrain,
neighbourhood context, vehicles, vegetation, and clutter without creating one
custom implementation class and one hand-maintained bounding representation per
semantic component. A universal scene graph would permit arbitrary relationships
but could become difficult to validate and support. Requiring every component to
author equivalent CSG, boundary-representation, render, collision, occupancy,
and bounding geometry would multiply representations and invite divergence.

The domain has meaningful structural differences:

- A house is a procedural aggregate containing facades/walls, roof, extensions,
  doors, and window assemblies.
- A window assembly has a bounded internal frame/pane/member graph because
  subdivisions, operable members, multi-plane bays, and decorative strips are
  not always expressible as one strict tree.
- A garden or front yard is primarily a rooted region-containment tree. Spatial
  adjacency, boundary sharing, and visibility are normally derived from compiled
  geometry; deliberate access connections reference named anchors.
- A car, shovel, tyre, bench, bin, tool, toy, item of garden furniture, and
  similar catalog object is an imported asset instance whose internal modelling
  is opaque to the residential grammar.

## Decision Drivers

- Keep terrain, building, entrances, paths, gardens, and extensions spatially
  coherent rather than generating independent object lists.
- Add ordinary asset variants without new Python classes or per-kind bounds code.
- Derive spatial indexes and broad-phase extents from authoritative geometry.
- Preserve exact window cleaning geometry and stable semantic ownership.
- Keep Genesis and asset-format details behind adapters.
- Avoid a universal graph, public CSG kernel, or public BRep contract.

## Considered Options

### Option 1: Flat List Of Semantic Objects

Every wall, pane, path, car, and garden patch is emitted directly into one list.
This is easy to serialize but loses aggregate ownership and encourages manual
placement, semantic-kind conditionals, and duplicated dimensions.

### Option 2: Universal Scene Graph

Every entity and region is a peer node connected through arbitrary typed edges.
This is expressive, but the graph schema, edge validity, traversal behavior,
cycle handling, and cross-domain rules become a second platform to maintain.

### Option 3: Full CSG Or Boundary-Representation Components

Every semantic component supplies exact solid operations and an equivalent
boundary model. This supports complex booleans but requires multiple geometric
representations for ordinary assets and creates unacceptable authoring,
validation, and synchronization cost.

### Option 4: Procedural Aggregates, Rooted Region Trees, And Asset Leaves

Small aggregate compilers own house, window, garden/site, and similar grammar.
They compile typed parameter records into a shared, small geometry vocabulary.
Imported assets remain leaf instances. A restricted ownership/attachment
hierarchy is flattened into an immutable scene after validation.

## Decision

Use Option 4.

The composition model has three categories:

1. **Procedural aggregate:** a code-bearing compiler for a domain family such as
   house, window assembly, or garden/site layout.
2. **Generated structural or region node:** a typed data record inside an
   aggregate, such as facade, roof, extension, door, pane, lawn, path, bed, or
   boundary region.
3. **Imported asset leaf:** a catalog instance such as a car, shovel, tyre,
   bench, bin, garden chair, tool, toy, or other opaque reusable mesh asset.

The primary hierarchy is a rooted, acyclic ownership/containment tree. Each node
has at most one structural parent. Only bounded aggregate-local relationships
may add non-tree links:

- Window assemblies may contain frame/pane/member and operability relationships.
- Garden adjacency, boundary sharing, and visibility are derived from compiled
  region geometry rather than stored redundantly.
- Deliberate connections and attachments reference named anchors, such as a path
  ending at a gate or steps meeting a door threshold.

House and terrain do not need to form one boolean solid. Their aggregate
interface records foundation footprint/datum and intentional embedding/support;
door thresholds expose anchors used by steps and paths; extensions attach to
building anchors; garden region trees respect building and access footprints.
The compiler validates those interfaces before flattening the scene.

All aggregates and asset leaves compile to a small shared geometry vocabulary,
initially height fields, oriented primitives, extruded polygons, and imported
triangle-mesh instances. Additional geometry forms require a cross-cutting need,
not one semantic asset request.

Bounds, broad-phase occupancy, spatial-index entries, and compound extents are
derived centrally from the compiled geometry and transforms. They are caches or
evidence, never separately authored truth. Geometry code dispatches on geometry
form; it does not dispatch on semantic kinds such as `CAR`, `WINDOW`, or `SHED`.
Imported assets provide verified scale/origin, mesh/material references,
provenance, optional generic collision proxy, and named anchors through a data
manifest. They do not implement component-specific bounding logic.

Imported-asset preparation is a shared offline pipeline: normalize units,
origin, orientation, and transforms; produce a bounded low-resolution runtime
mesh; derive bounds; and optionally generate a still-coarser collision proxy
from a small vocabulary such as box, capsule, cylinder, convex hull, or low-
count convex decomposition. The manifest records source and derived hashes,
processing revision, triangle counts, scale, collision representation, proxy
form where used, and fit evidence.

Collision follows interaction role. A reachable or protected imported asset
remains collidable and normally uses its aggressively decimated runtime mesh for
both rendering and collision. This preserves contact/fall/stuck evidence when an
avoidance policy fails. A separate conservative proxy is optional when measured
cost or unreliable mesh collision justifies it. The compiler unions every
robot/task/fault/recovery envelope into a conservative 3D task interaction
region. An asset entirely outside that region must be `KINEMATIC_VISUAL` and omit
physics collision geometry; an asset touching or inside it remains collidable or
dynamic. Visual-only status must not be inferred merely because policy should
avoid an asset or because it is small, random clutter, or imported.

CSG or mesh booleans may be private implementation details of an aggregate
compiler when needed, for example wall aperture generation. No component is
required to expose CSG operations or an equivalent BRep through the public scene
contract.

## Consequences

### Positive

- House, terrain, entrances, paths, and gardens share explicit interfaces.
- New imported assets and visual variants are normally data-only additions.
- Spatial bounds cannot silently diverge from compiled geometry.
- The garden model remains understandable as a tree while derived adjacency is
  still available for navigation and validation.
- Complex window topology remains local to the window aggregate.
- The flattened scene remains simple for Genesis materialization and policy
  evaluation.

### Negative Or Cost

- Aggregate compilers need clear ownership boundaries and stable anchor schemas.
- Some relationships are derived after geometry compilation rather than directly
  available during early grammar selection.
- Imported assets require validation of scale, origin, transforms, provenance,
  decimation, and optional coarse collision proxies.
- A genuinely new geometry form affects the shared geometry kernel and requires
  broader tests.

### Follow-Up Work

- Replace semantic-object-specific box construction with a discriminated shared
  geometry contract and centrally derived bounds.
- Define house foundation, aperture, extension, door-threshold, gate, path, step,
  and terrain-support anchors/interfaces.
- Define the rooted garden-region schema and the rules that derive adjacency,
  shared boundaries, and access connectivity.
- Define the imported-asset manifest and generic mesh validation/materialization
  path.
- Define the offline normalization/decimation and conservative proxy-generation
  pipeline with versioned outputs and quality/performance reports.
- Add static or architectural tests preventing semantic-kind dispatch inside
  bounds and generic geometry materialization code.

## Validation And Revisit Trigger

Validate the decision by demonstrating all of the following:

- A new car or clutter mesh can be added through an asset manifest without new
  bounds, overlap, or Genesis-materialization code.
- Representative shovel, tyre, bench, bin, and garden-furniture assets use
  rendered-and-collidable decimated runtime meshes within versioned budgets;
  optional generic coarse proxies have verified fit and no asset-specific code.
- A new house arrangement using existing node and geometry forms requires only
  aggregate configuration or local grammar composition.
- A front/side/rear garden compiles from one rooted region tree; adjacency and
  connectivity evidence match the compiled geometry without duplicated edges.
- Derived bounds contain transformed source geometry and remain deterministic
  across LOD and asset variants.
- Foundation/terrain, door/step/path, extension/house, and gate/access interfaces
  pass generic support, attachment, and connection validation.

Revisit if measured authoring or runtime evidence shows that the restricted
hierarchy cannot express required residential topology, or that another scene
composition framework materially reduces maintenance without weakening the
simulator-neutral and deterministic contracts.
