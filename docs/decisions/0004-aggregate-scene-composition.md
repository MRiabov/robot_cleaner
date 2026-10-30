# 0004: Compose Procedural Aggregates And Imported Asset Leaves

Status: Accepted Date: 2026-07-12 Owner: Maksym Riabov Related requirements:
Software implementation plan, Milestone 8 Related architecture:
[Simulation architecture](../software/simulation/architecture.md) Related pull
requests: #22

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

The pinned `genesis-world==1.2.2` has a supported OpenUSD boundary:
`gs.morphs.USD` accepts `.usd`, `.usda`, `.usdc`, and `.usdz`, while
`scene.add_stage()` discovers rigid entities and imports supported geometry,
materials, and USD Physics joints. It requires Genesis's optional `usd` extra/
`usd-core`. See the official
[Genesis USD import contract](https://genesis-world.readthedocs.io/en/latest/user_guide/assets/usd_import.html).
OpenUSD provides standard stages, layers, references, payloads, instances, and
variant selections for composed 3D assets; see the official
[OpenUSD introduction](https://openusd.org/dev/intro.html). Those capabilities
now match the repeated asset, hierarchy, variant, and inspection work M8
otherwise starts to reproduce, but they do not supply residential task semantics
or validation.

## Decision Drivers

- Keep terrain, building, entrances, paths, gardens, and extensions spatially
  coherent rather than generating independent object lists.
- Add ordinary asset variants without new Python classes or per-kind bounds
  code.
- Derive spatial indexes and broad-phase extents from authoritative geometry.
- Preserve exact window cleaning geometry and stable semantic ownership.
- Keep Genesis and asset-format details behind adapters.
- Avoid a universal graph, public CSG kernel, or public BRep contract.
- Avoid maintaining a bespoke 3D scene interchange, hierarchy, instancing,
  variant, and inspection format when Genesis already imports OpenUSD stages.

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

### Option 5: Option 4 With A Generated OpenUSD Delivery Stage

Keep Option 4 as the typed procedural and task model, validate and flatten its
shared geometry, then compile that result one-way into OpenUSD for 3D assembly,
asset references, conditionally supported instances, material bindings, render
purpose, collision/physics declarations, inspection, and Genesis environment
import. USD is a derived delivery artifact rather than an editable or parallel
source of domain truth.

## Decision

Use Option 5: retain Option 4 for domain composition and add the generated
OpenUSD delivery stage after neutral validation.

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

Terrain is the one scene-base exception to ordinary aggregate multiplicity.
Each scene owns exactly one canonical height map spanning the declared ground
footprint and materializes exactly one native Genesis `gs.morphs.Terrain`.
Public, active-lot, neighbouring, hard and soft ground are regions of that map,
not separate terrain aggregates, planes, or supporting boxes. The house,
garden/front-yard/backyard region trees, structures and imported-asset leaves
compose and ground on top. Multi-valued structural geometry may join or replace
the height surface locally, but cannot introduce overlapping hidden support.

All aggregates and asset leaves compile to a small shared geometry vocabulary,
initially the one scene-wide height field, oriented primitives, extruded
polygons, and imported triangle-mesh instances. Additional geometry forms
require a cross-cutting need, not one semantic asset request.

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
region. An asset entirely outside that region must be `KINEMATIC_VISUAL` and
omit physics collision geometry; an asset touching or inside it remains
collidable or dynamic. Visual-only status must not be inferred merely because
policy should avoid an asset or because it is small, random clutter, or
imported.

CSG or mesh booleans may be private implementation details of an aggregate
compiler when needed, for example wall aperture generation. No component is
required to expose CSG operations or an equivalent BRep through the public scene
contract.

### OpenUSD Delivery Boundary

The immutable typed scene specification, aggregate inputs, geometry records,
task oracle, spawn candidates, generation decisions, interaction roles, and
validation evidence remain authoritative. They compile in stable semantic-ID
order into:

1. a generated OpenUSD environment stage containing the composed architectural,
   garden, vegetation, imported-asset, neighbourhood, render, and collision
   geometry supported by this boundary; and
2. a versioned sidecar manifest mapping every materialized-geometry semantic ID
   and geometry/material/collision digest to one stable semantic root prim, its
   owned child prims, source aggregate or asset, interaction role, and expected
   Genesis runtime locator or visual-only result.

Non-geometric region, task, spawn, route, or evidence IDs remain manifest-only;
the exporter does not create dummy prims for them. Every emitted geometry prim
is owned by exactly one semantic root. Several child prims may represent one
semantic object, for example separate visual and collision geometry. Conversely,
batching may place several semantic roots in one Genesis entity, but the sidecar
must retain an unambiguous per-root subgeometry/runtime locator. Entity identity
alone is therefore not the semantic mapping contract.

The stage is never accepted as hand-edited input and is never reverse-imported
to recover generator or task state. No custom USD schema is required in M8.
Only minimal namespaced `customData` or prim metadata needed for stable mapping,
provenance, and diagnostics may be emitted; policy, task-oracle, cleanability,
support/stability, route, spawn-qualification, and authorization semantics stay
in typed contracts and cannot be inferred from arbitrary USD relationships.

The exporter uses a deterministic root namespace and stable prim paths derived
from semantic IDs through a recorded reversible escaping rule. It authors prims,
children, references, instances, variant selections, transforms, material
bindings, visibility and render purpose, and collision/physics declarations in
sorted order. Native USD instancing is enabled only after the Genesis importer
passes semantic mapping, appearance, collision, and performance parity; ordinary
USD references do not imply instanceability. A canonical stage-inventory digest
covers resolved prim paths, types, transforms, geometry and asset hashes,
material bindings, selected variants, interaction mappings, and references/
enabled instances independently of incidental binary-file serialization
metadata. USDA may be retained for small fixtures and review; USDC may be a
derived cached representation for larger generated scenes. Neither replaces the
neutral manifest digest.

Normalized, aggressively decimated GLB remains the portable prepared mesh owned
by the asset pipeline. The pipeline deterministically derives a reusable USD
asset layer from that GLB for stage references and any parity-approved
instances; geometry counts, bounds, transforms, material slots, UVs, and
source/derived hashes must agree. There is no independently modelled USD copy.
High-detail source meshes still never reach the generated stage or Genesis.

Genesis 1.2.2 loads supported rigid USD content through `gs.morphs.USD` and
`scene.add_stage()` inside `src/robot_cleaner/simulation/genesis/`. The adapter
owns any required USD-to-Genesis conventions, including WXYZ/XYZW quaternion
conversion, collision/visual prim naming, fixed/dynamic treatment, material
translation, and stable prim/entity mapping. `KINEMATIC_VISUAL` objects must
remain renderable without collision, contact, constraints, or rigid-body state;
the implementation cannot relabel them as fixed physics bodies merely to make
stage import convenient.

`scene.add_stage()` is not mandated as the sole loader. A mixed-role stage may
require the adapter to enumerate resolved USD components and select a
role-appropriate Genesis materialization path. USD geometric primitives should
remain primitives: the pinned Genesis parser recognizes `UsdGeom.Cube`,
`Sphere`, `Capsule`, `Cylinder`, and `Plane` as corresponding native geometry
types. The adapter may therefore translate a resolved `UsdGeom.Cube` to the
equivalent native box path instead of using arbitrary triangle-mesh collision.
Existing `gs.morphs.Box` usage is removed only when it bypasses the compiled
stage/sidecar or duplicates semantic-specific materialization; a shared
geometry-form loader may continue to use `gs.morphs.Box` as a verified import
optimization. Direct and USD-mediated primitive paths must match size, pose,
contacts, collision type, render appearance, reset behavior, and measured cost.

The generated environment stage deliberately does not replace:

- the URDF/Xacro robot description and its stable link/joint contract;
- the one neutral scene-wide height-map truth or its one native
  `gs.morphs.Terrain` materialization for collision-bearing continuous terrain;
- supported localized Genesis beyond-rigid-body ground compositions; or
- task, policy, observation, training-truth, or evaluator-oracle records.

Genesis therefore assembles the USD environment content, native terrain, robot,
and supported dynamic/non-rigid elements behind one adapter. The sidecar proves
that this mixed materialization is one coherent scene rather than disjoint or
silently duplicated geometry.

## Consequences

### Positive

- House, terrain, entrances, paths, and gardens share explicit interfaces.
- New imported assets and visual variants are normally data-only additions.
- Spatial bounds cannot silently diverge from compiled geometry.
- The garden model remains understandable as a tree while derived adjacency is
  still available for navigation and validation.
- Complex window topology remains local to the window aggregate.
- OpenUSD supplies standard hierarchy, references, conditional instances,
  variants, materials, inspection, and portable generated 3D artifacts without
  taking ownership of residential or task semantics.
- Genesis can import supported environment content from the generated stage
  instead of requiring one semantic-kind-specific materializer per object.

### Negative Or Cost

- Aggregate compilers need clear ownership boundaries and stable anchor schemas.
- Some relationships are derived after geometry compilation rather than directly
  available during early grammar selection.
- Imported assets require validation of scale, origin, transforms, provenance,
  decimation, and optional coarse collision proxies.
- A genuinely new geometry form affects the shared geometry kernel and requires
  broader tests.
- `usd-core` becomes an explicit locked M8 dependency and contributors working
  on the exporter need basic OpenUSD stage/prim/reference knowledge.
- USD export/import, Genesis support differences, material fidelity, prim/entity
  identity, and deterministic stage inventory require parity tests.
- Native terrain, URDF robot, and non-rigid elements remain mixed adapter paths;
  USD organizes environment geometry but is not the entire simulator state.

### Follow-Up Work

- Replace semantic-object-specific box construction with a discriminated shared
  geometry contract and centrally derived bounds.
- Define house foundation, aperture, extension, door-threshold, gate, path,
  step, and terrain-support anchors/interfaces.
- Define the rooted garden-region schema and the rules that derive adjacency,
  shared boundaries, and access connectivity.
- Define the imported-asset manifest and generic mesh validation/materialization
  path.
- Define the offline normalization/decimation and conservative proxy-generation
  pipeline with versioned outputs and quality/performance reports.
- Implement the deterministic neutral-scene-to-OpenUSD exporter, reusable asset
  layers, sidecar mapping, stage validator, and Genesis USD/native-primitive
  loader.
- Remove paths that materialize semantic objects while bypassing the compiled
  stage and sidecar after every supported M8 geometry and interaction role
  passes parity. Retain shared geometry-form native-primitive loading when
  evidence shows it preserves primitive collision or performance; this is one
  importer, not a second scene model.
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
- Foundation/terrain, door/step/path, extension/house, and gate/access
  interfaces pass generic support, attachment, and connection validation.
- A fixed nested-transform fixture, architectural scene, imported-asset scene,
  and mixed-role neighbourhood compile to USD and load through Genesis with one
  semantic root prim per materialized geometry ID, complete child-prim
  ownership, and unambiguous entity/subgeometry or visual-only runtime locators.
- A neutral oriented box exported as `UsdGeom.Cube` remains native box collision
  in Genesis and matches the existing `gs.morphs.Box` fixture across pose, size,
  contacts, reset behavior, render evidence, and build/step cost.
- Neutral versus resolved-USD versus Genesis transforms, bounds, geometry
  digests, material assignments, collision roles, and visibility agree within
  declared numeric/image tolerances.
- `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, and `KINEMATIC_VISUAL` retain their
  required physics behavior; visual-only context acquires no rigid state.
- Repeated compilation produces the same canonical stage-inventory and sidecar
  digests. Missing prims, extra prims, stale assets, bad references, unsupported
  physics/material features, or mapping collisions fail before policy use.
- Fixed cold/warm comparisons report export, stage-open, Genesis build/reset/
  step/render time, memory, entity/prim/mesh/material counts, and artifact size;
  the checked-in M8 budgets remain satisfied.

Revisit if Genesis cannot preserve required geometry, role, material, identity,
or runtime budgets through USD; if deterministic export cannot be achieved; or
if maintaining USD plus its sidecar and native terrain/robot/primitive import
paths costs more than a simpler evidence-backed boundary. Reverting requires the
same fixed-scene parity evidence and must not weaken the simulator-neutral or
task contracts.
