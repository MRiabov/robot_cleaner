# 0005: M8 CC0 Asset Sourcing And R2 Distribution

Status: Accepted
Date: 2026-07-12; amended 2026-07-18 to select Cloudflare R2
Owner: Maksym Riabov
Related requirements: PRD `ENV-005`, `ENV-009`, and `ENV-010`; M8 imported-asset and realistic-rendering requirements
Related architecture: [Simulation architecture](../software/simulation/architecture.md#516-realistic-rendering-pipeline)
Related pull requests: TBD

## Context

M8 needs residential models, surface textures, and environment lighting for a
software-only research proof of concept. The result should be visually coherent
and attractive enough for investor review, but it is not a production renderer
or a final sim-to-real perception dataset. A small number of carefully selected,
high-quality assets decimated to measured runtime budgets is preferable to a
large visually inconsistent library.

The project owner expects commercial deployment, real-world training data, and
a replacement rendering/perception pipeline much later. The current M8 phase is
non-commercial research and prototype validation. Asset acquisition should be
proportionate to that phase without losing provenance or reproducibility.

Poly Haven publishes its models, textures, and HDRIs under CC0 and allows
modification and redistribution. Its website and public API access have terms
separate from the asset license; the public API currently permits reasonable
non-commercial use. Third-party datasets that mention or mirror Poly Haven are
not authoritative asset sources for M8.

The project already operates a Cloudflare account with private R2/S3 access.
R2 provides project-owned object storage, selective downloads, content-addressed
keys, and ordinary S3 tooling without making upstream marketplace availability
part of every render. Upstream acquisition and project distribution therefore
remain separate concerns.

Evidence:

- [Poly Haven asset license](https://polyhaven.com/license)
- [Poly Haven public API terms](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md)
- [ambientCG CC0 asset library](https://ambientcg.com/)
- [Blendkit license definitions](https://www.blenderkit.com/docs/licenses/)
- [Sketchfab download API and attribution guidance](https://sketchfab.com/developers/download-api/guidelines)
- [Genesis supported mesh formats](https://genesis-world.readthedocs.io/en/latest/user_guide/getting_started/hello_genesis.html)
- [Genesis OpenUSD stage import](https://genesis-world.readthedocs.io/en/latest/user_guide/assets/usd_import.html)

## Decision Drivers

- Free and redistributable external assets with simple, auditable licensing.
- Investor-review visual coherence rather than maximum catalog size.
- Deterministic, convenient fetching for background agents and CI.
- Stable revisions and hashes even when upstream assets later change.
- Low runtime geometry, texture, entity, and memory cost.
- Separation of high-quality source assets, derived render LODs, and coarse
  collision proxies.
- A clean retirement path when real-world data replaces the PoC renderer.

## Considered Options

### Option 1: Fetch Directly From Upstream Providers During Every Build

This avoids hosting a derived pack, but makes builds dependent on provider
availability, mutable upstream files, authentication or API terms, and repeated
large downloads. It also makes deterministic review harder.

### Option 2: Consume An Unofficial Asset Mirror

This is convenient but weakens authority, provenance, version selection, and
confidence that every redistributed file retains the claimed upstream license.
No authoritative provider mirror was found.

### Option 3: Curate And Publish A Project-Owned R2 Pack

Selected upstream CC0 assets are downloaded once, normalized, decimated,
reviewed, and published as immutable content-addressed objects with provenance
and hashes. Consumers fetch a Git-tracked lock manifest. This adds a preparation
and publishing step but gives M8 a small, coherent and reproducible asset
boundary.

### Option 4: Commit Every Asset Directly To The Git Repository

This makes offline use straightforward but bloats normal clones and repository
history with source meshes, textures, and HDRIs. Tiny fixtures remain useful in
Git; the complete review pack does not.

## Decision

M8 selects Option 3, with small repository fixtures from Option 4.

### Upstream Acquisition

1. Poly Haven is the primary source for high-quality CC0 models, vegetation,
   PBR materials, and HDRIs. During the current non-commercial M8 phase, tooling
   may use the public API reasonably to discover and selectively download the
   assets named by the curated manifest. It must not bulk-mirror the library.
2. ambientCG is the preferred supplement for CC0 brick, render, roof, concrete,
   paving, stone, gravel, dirt, soil, grass, timber, metal, and similar PBR
   surface sets.
3. Individually selected Blendkit or Sketchfab assets may fill missing cars,
   vans, bicycles, or residential props only when the individual asset is
   explicitly CC0 and its original author, page, license, and source hash are
   recorded. Royalty-free, attribution, share-alike, non-commercial,
   no-derivatives, and editorial assets are outside the default external-asset
   allowlist.
4. Simple generic unbranded project-authored Blender models fill gaps where no
   visually coherent CC0 asset exists, but they must still use realistic
   proportions, recognizable construction and coherent residential materials.
5. Kenney, Quaternius and comparable deliberately stylized or toy-like low-poly
   packs are excluded from the accepted M8 visual-asset catalog. They cannot be
   selected by `ci_fast`, `review`, `perception_eval`, fixed business/reference
   scenes, distant neighbourhood context or the `ENV-012` corpus. They may
   appear only in isolated loader/unit fixtures explicitly marked
   `debug_fixture_only`; those fixtures are not M8 visual, diversity, rendering
   or investor-review evidence.

This is a visual-quality boundary independent of licensing. A CC0 asset can
still be unsuitable. M8 obtains performance by decimating and texturing
realistically proportioned assets, not by substituting an intentionally
stylized source. Decimation may reduce small detail and triangle count, but it
must preserve believable proportions, silhouette, major construction, material
regions and recognition in the required in-scene cameras.

Every selected external asset remains individually reviewable. M8 does not copy
provider thumbnails, descriptive text, or catalog metadata wholesale; it stores
only the asset files and factual provenance required for reproducibility and
license review.

### Initial Curated Pack

The first pack is deliberately small:

- `15-30` foreground/context model families, covering the required vehicle,
  bicycle, bin, furniture, tool, tyre, hose/cable, planter, vegetation, and
  street-furniture categories;
- `16-24` coherent residential material families covering facades, roofs,
  frames, hard/loose/soft-risk ground, walls/fences, metal, timber, vegetation,
  vehicles, and clutter; and
- `3` environment-lighting assets covering overcast, bright broken cloud, and
  low-angle cloudy/evening review conditions.

The compressed derived dataset has an initial `1 GiB` upper budget. Asset-level
triangle, texture, and LOD budgets remain measured catalog values rather than
one universal polygon limit. The pack may grow only when a required M8 fixed
scene or coverage predicate identifies a missing visual family.

### Processing And Runtime Format

- Original sources are preserved in an ignored, provider- and revision-scoped
  review cache while their derived meshes remain under visual review. They are
  never loaded by Genesis or included in the ordinary derived pack. Successful
  preparation records the exact cache path in its acquisition lock; failed
  preparation retains the named scoped workspace for diagnosis. A source bundle
  is deleted only after explicit approval of its derived meshes, so decimation
  can be adjusted without reacquiring the upstream asset.
- Authenticated marketplace acquisition may read a local secret only at command
  execution. BlenderKit overlays pin public CC0 metadata and downloaded source
  hashes, use a separately installed headless Blender executable for `.blend`
  conversion, and record the executable version. API keys, signed download URLs,
  `.blend` files and intermediate source GLBs are excluded from the repository,
  derived pack and ordinary CI. The Blender executable is intentionally not a
  Python project dependency because its embedded Python ABI is release-specific.
- The offline preparation pipeline normalizes real-world metres, origin,
  orientation, mesh/material names, UVs, and texture channels.
- Derived render assets use normalized GLB as the portable prepared mesh. Every
  accepted LOD has a stable hash and visual-review record. Under Decision 0004,
  the same deterministic pipeline derives a reusable USD asset layer for scene
  references and any importer-parity-approved instances; topology counts,
  bounds, transforms, UVs, material slots, LOD identity, and hashes must agree
  with the GLB. The USD layer is not an independently authored model and its
  failure invalidates the derived asset.
- Textures are resized and channel-packed only through a versioned deterministic
  process. Foreground review assets provisionally use at most `1024 px` per
  texture dimension; ordinary and distant assets use `512 px` or less unless a
  measured review defect justifies an exception.
- Collision remains an explicit catalog decision: reachable or protected objects
  default to their aggressively decimated rendered runtime mesh as collision and
  may use a still-coarser proxy only when measured cost or behavior requires it;
  every object entirely outside the compiled task interaction region is visual-
  only and non-collidable.

Imported ordinary objects have a high-quality source asset and one or more
aggressively decimated runtime meshes. Genesis never loads the source asset. For
an object inside any normal, fault, or recovery interaction envelope, the
selected runtime mesh is both rendered and collidable. Collision is necessary
even though the policy is expected not to touch the object: a failed policy must
be able to strike the car, bicycle, tree, bin, or clutter, become stuck, tip, or
record protected-property contact instead of passing through it.

The reviewed, textured runtime GLB remains the visual representation. Genesis's
preferred URDF parser does not accept GLB mesh elements, and a number of valid
render meshes are open or self-intersecting surfaces that cannot directly
support a reliable signed-distance field. The Genesis adapter therefore keeps
the GLB on a separate collision-disabled Kinematic visual entity and derives a
content-addressed, revisioned watertight OBJ collision mesh before rigid scene
construction. Already-watertight OBJ inputs pass through unchanged only when
they also meet the applicable collision budget. Preparation preserves valid
closed components, closes only meaningful open components, removes zero-volume
debris, and uses conservative voxel wrapping only as a bounded fallback. The
result must contain the source bounds and must not exceed the family's
authoritative O8 triangle ceiling: `900` by default, `300` for the tiny/simple
tier, or the named `1,500` complex-mesh exceptions. The repository's
50,000-face non-terrain SDF ceiling remains only an absolute Genesis guardrail,
not an asset budget. The derivation fails closed when these properties cannot be
proved. Visual review renders the unchanged GLB and the collision mesh as
separate canonical passes; the collision mesh is solver input and never
replaces or repairs the reviewed render asset.

The compiler unions every interaction envelope into the conservative 3D task
interaction region. Every object entirely outside that region is
`KINEMATIC_VISUAL` and non-collidable; any touching/inside object remains
collidable or dynamic. An optional still-coarser primitive or
convex proxy may replace runtime-mesh collision when the decimated mesh exceeds a
measured collision budget or behaves unreliably, but a separate proxy is not the
default or a universal requirement.

External assets may be visually static or use deterministic simulation-time
kinematic/render animation while their complete swept visual volume stays outside
the task interaction region. They never acquire collision or rigid dynamics for
visual motion. A trajectory that would touch the region is a collidable scenario
object, not external visual context.

Initial maximum runtime triangle budgets are:

| Imported family | Active-property rendered-and-collidable mesh | Distant visual-only mesh |
| --- | ---: | ---: |
| Car or van | `12,000` | `3,000` |
| Bicycle | `5,000` | `1,000` |
| Bin, bench, table, large planter or large tool | `3,000` | `800` |
| Shovel, tyre, toy, pot or small clutter | `1,000` | `300` |
| Tree or large vegetation cluster | `8,000` | `2,000` or billboard |

These are ceilings, not targets. The preparation pipeline uses fewer triangles
when the required review cameras retain the recognizable silhouette and the
collision result still represents a meaningful obstacle. An asset-specific
exception requires a failed visual review at the ceiling plus measured renderer
and collision-budget allowance.

O8's ordinary-object preparation uses a deliberately stricter `900`-triangle
default and `300`-triangle tiny/simple tier. Fewer than twenty percent of its
fifteen families may use at most `1,500` triangles when a complex or physically
large mesh fails recognition at `900`. The post-conversion prepared GLB count is
authoritative; source and Blender edit-mesh counts do not satisfy the ceiling.

When a separate collision proxy is justified, its initial maximum complexity is:

- ordinary clutter: one primitive or one convex hull with at most `32` vertices;
  at most four primitives only when one cannot conservatively express the
  clearance envelope;
- car or van: at most eight primitives, or at most four convex hulls with at most
  `32` vertices each;
- bicycle, shovel, hose reel, bin or furniture: at most two boxes/capsules/
  cylinders by default and four only with recorded clearance evidence;
- tree: trunk cylinder/capsule plus at most two simple canopy/branch-clearance
  volumes when mast contact is possible; and
- `KINEMATIC_VISUAL` context: zero collision primitives, hulls, contacts, or
  constraints.

Each asset catalog entry declares `runtime_mesh`, `proxy`, or `none` as its
collision representation. `STATIC_COLLIDABLE` and collision-relevant
`DYNAMIC_RIGID` assets default to `runtime_mesh`, causing the selected decimated
geometry from its referenced USD asset layer to render and collide. `proxy`
keeps the same visible geometry but moves collision to a separate invisible
bounded-complexity shape. `KINEMATIC_VISUAL` requires `none`. Diagnostic
profiles show whichever collision representation is active. Source GLB, runtime
LOD, derived USD asset layer, and optional proxy hashes remain explicit under
the owning semantic object.

### R2 Distribution

The private `robot-cleaner-development-assets` R2 bucket is the project-owned
development distribution boundary. Non-secret bucket and key-prefix coordinates
are tracked in `config/assets/r2-development-v1.json`; S3 credentials and the
account-specific endpoint remain in ignored `.env.r2` or process environment.
Every blob uses `v1/sha256/<first-two-hex>/<sha256>` as its immutable object key.
Git-tracked lock manifests map human-meaningful logical paths to those keys and
record the expected byte size, media type, SHA-256, provider, provider asset ID,
license, source URI/revision, and deterministic derivation revision.

The commands in [the R2 asset-store guide](../development/r2-asset-store.md)
publish prepared directories or a complete mixed-provenance O8 catalog, verify
remote metadata, and explicitly fetch a locked pack. A complete catalog lock
contains portable catalog and runtime manifests whose paths are relative to the
pack root; producer-worktree paths never enter the distributed closure.
Publishing reuses an existing object only when its stored SHA-256 metadata and
byte size match; a mismatch at a content-addressed key fails rather than
overwriting it. Fetching downloads to a uniquely named temporary file, verifies
byte size and SHA-256, and atomically installs the result beneath an ignored
output root.

Tiny license-safe fixtures needed by always-on tests remain in Git. Runtime and
tests never fetch R2 objects implicitly. A render, evidence, or evaluation task
that requires the complete pack either runs the explicit fetch command first or
uses an owning render recipe whose explicit first phase materializes a required
Git lock. It then consumes only the primary checkout's shared verified cache.
Missing or corrupt locked objects fail the consumer; render recipes never fall
back to source acquisition, Blender export, normalization, or decimation.
Remote Lightning worktrees follow the same lock. Git-visible source
synchronization excludes `.env.r2`; a separate digest-aware SSH-stdin step
provisions only the three required S3 variables to the persistent Studio.

GLB, PNG/JPEG, ZIP, and compressed USD payloads are already compressed or
selectively useful as individual files. The store therefore does not wrap every
pack in another archive: doing so would add CPU cost and force a full archive
transfer when one texture or LOD changes. Source archives may remain in their
provider-supplied compressed form, while prepared files retain independent
content-addressed keys for cross-pack deduplication.

## Consequences

### Positive

- Coding agents and CI receive one convenient, immutable download boundary.
- The review portfolio stays small, coherent, attractive, and performance-
  bounded.
- CC0 provenance and derived hashes remain auditable per asset.
- Upstream changes or disappearance cannot silently change a fixed M8 result.
- Runtime code consumes normalized GLBs and never depends on marketplace APIs.

### Negative Or Cost

- The project must curate, visually review, prepare, and publish the first pack.
- Poly Haven and ambientCG alone may not contain every desired vehicle or prop.
- R2 publication and remote fetch require narrowly scoped S3 credentials.
- The pack is a PoC artifact likely to be retired rather than evolved into the
  eventual real-world training corpus.

### Follow-Up Work

- Add the selective upstream acquisition and license-record schema to `AST-1`.
- Add deterministic GLB/texture preparation, LODs, and proxies under `AST-1/2`.
- Select and visually approve the initial pack under `AST-3` and `REN-2`.
- Add reviewed asset-lock manifests as each O7/O8/material family is accepted.
- Replace the currently shared S3 credential with a read-only Lightning-specific
  credential before the first accepted asset lock is used for routine renders.

## Validation And Revisit Trigger

Validate this decision when the initial fixed reference scenes render with the
curated pack and satisfy asset-quality, licensing, visual-review, and performance
gates. Revisit it if:

- reasonable API acquisition no longer fits the current non-commercial phase;
- a provider changes asset licenses or access terms;
- the required investor-review portfolio cannot fit within the pack budget;
- R2 distribution becomes unreliable or its transfer cost exceeds the saved
  preparation/render time;
- M8 requires substantially more asset diversity than the fixed scenes justify;
  or
- real-world data and the replacement perception/rendering pipeline make the
  PoC asset pack obsolete.
