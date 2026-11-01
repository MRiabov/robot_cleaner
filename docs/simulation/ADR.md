# Simulation decisions

Numbered decisions owned by the simulation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 01. Blender is not the authoritative static renderer

**Decided:** Blender is not the authority for static review or data-adequacy
images, and this entry is kept so it is not reopened.
[04](#04-openusd-stays-as-the-scene-interchange-format) keeps OpenUSD and the
renderer-neutral lifecycle, and
[05](#05-blender-is-one-optional-renderer-behind-the-render-contract) keeps
Blender optional behind it.

**Why:** authority would put a Blender-versus-simulator parity corpus and an
external executable on the acceptance path, and the acceptance path needs
neither. Draft PR [#224](https://github.com/MRiabov/robot_cleaner/pull/224) did
show reusable USD import, cached `.blend` files, aligned passes, and far cheaper
scene reuse than rebuilding Genesis, but not acceptable images: textures,
authored lighting, and shadows were disabled and the views were hard to read.

**Rejected:** Blender 5.2 with Eevee as the authoritative renderer for every
static review and data-adequacy source image, behind a prepare, render, release
lifecycle, with the simulator keeping physics, motion, and sensor capture.

2026-10-29

### 02. OpenUSD prims are read back once, not once per layer

**Decided:** each prim is read back from the OpenUSD stage once, and the ordered
list of prims is passed forward through the composition layers, so each layer
hashes and validates only the prims it adds. The resulting
`stage_inventory_digest` is byte-identical to a full readback. An OpenUSD stage
loaded from disk, with no list passed in, still gets the full readback, so a
tampered OpenUSD stage is still rejected.

**Why:** every vertex was being read back once per layer and twice per
validation. On a 2,134-prim, three-layer scene, authoring fell from 4.39 s to
2.41 s with the digest unchanged.

**Rejected:** a shared base layer with a per-scene delta, because terrain,
topology, and street context all vary by seed and would never be shared;
memoizing whole scenes, which helps only exact repeats.

2026-07-25

### 03. MuJoCo replaces Genesis as the simulator backend

**Decided:** MuJoCo (pinned at `3.17.0` when the dependency is added) owns
reset, stepping, and simulation time, behind the same simulator-neutral
contracts. It loads `p0_robot.urdf` through `MjSpec` and adds the free base and
actuators, then the passive stiffness, brush tufts, and collision filtering P0
needs, at build time. URDF is an import format for MuJoCo, not its native one:
the parser accepts a subset and does not schema-check it, so the URDF stays the
description source and every MuJoCo-only setting is added in the spec rather
than a second hand-maintained MJCF. The physics scene is built from
`ResidentialSceneSpec`, not from OpenUSD: the height field becomes an `hfield`,
boxes stay boxes, and prisms and roofs become convex meshes. A run may render
with MuJoCo's OpenGL viewer, with Filament, with Blender, or not at all, and the
renderer never changes simulated behaviour. Genesis was frozen and then removed
on 2026-11-01 by an explicit owner decision, before the cleaning and navigation
reruns passed; [the simulation todo](todo.md) still holds those steps. No
acceptance had happened when it was removed, so the removal closed no
capability.

**Why:** on the developer laptop, Genesis took 98.7-220.6 s to build a scene and
stepped below real time; MuJoCo compiled the same scenes in 4.4-7.4 ms and
stepped at 4.5-15x real time with the brush in contact, in about 129 MB
([CPU benchmark](experiments/2026-10-29-mujoco-cpu-benchmark.md)).

**Rejected:** optimizing Genesis further; Isaac Sim, which needs an NVIDIA GPU;
Drake, slower for the fidelity claimed; PyBullet, weaker contact.

2026-10-29

### 04. OpenUSD stays as the scene interchange format

**Decided:** OpenUSD stays, together with the prepare, render, and release
contract in `simulation/infrastructure/rendering/offline.py`.

**Why:** the USD export calls no Genesis API, so it survives the backend
change, and dropping it loses the review imagery for no structural gain.

**Rejected:** dropping USD, which loses the review imagery for no structural
gain.

2026-10-29

### 05. Blender is one optional renderer behind the render contract

**Decided:** Blender is one optional renderer behind the prepare, render, and
release contract, not the renderer. The render path is a `render` extra
(`usd-core`, `openimageio`).

**Why:** the renderer contract already exists, so a later renderer only has to
implement the same three steps.

**Rejected:** authoritative Blender
([01](#01-blender-is-not-the-authoritative-static-renderer)); a mandatory
renderer dependency.

2026-10-29

### 06. Rendering sidecar fields drop the Genesis prefix

**Decided:** the sidecar fields `genesis_entity_name` and `genesis_locator`
become `entity_name` and `entity_locator`, without aliases.

**Why:** the sidecar describes the rendering scene, not the simulator, and a
field name that names one backend would force every later renderer to carry it.

**Rejected:** keeping the `genesis_` prefix, which ties the sidecar to one
backend; aliases, which keep two names for one field.

2026-10-29

### 07. The specification is the physics input; the OpenUSD stage is the render

**Decided:** a simulator backend builds physics from `ResidentialSceneSpec`: the
height map becomes an `hfield`, boxes stay boxes, prisms and roofs become convex
meshes, and one scene object per semantic id becomes one body or geom. The
OpenUSD stage is generated from the same specification for review, offline
rendering, and interchange. The OpenUSD stage is not a physics input, and no
backend reads it to build dynamics.

The two derivations are compared by a bounds check per semantic id, and a review
image that shows geometry the solver did not use is a defect in the review
image. A scene object physics uses that the OpenUSD stage does not carry is a
review defect, not a parity result.

**Why:** the MuJoCo benchmark already builds generated scenes this way — the
height field, boxes, gable and hip meshes, free bodies, visual-only geoms, and
the URDF robot — and compiles them in `7.4 ms` while stepping `4.5` to `15`
times real time with the brush in contact
([the benchmark](experiments/2026-10-29-mujoco-cpu-benchmark.md)). Building from
the OpenUSD stage would need `UsdPhysics` and `mjcPhysics` authored across the
exporter, and it depends on an importer MuJoCo marks experimental, for no
capability the specification does not already provide.

**Rejected:** authoring physics into the OpenUSD stage and importing it. If the
bounds check proves insufficient for review honesty, that route is the recorded
fallback: the exporter gains the physics schemas and the backend imports the
OpenUSD stage.

2026-10-31

### 08. One entry point validates and builds

**Decided:** one call takes an `EnvironmentFactoryRequest`, verifies the scene
artifacts, the revisions, and the spawn, and then builds the scene. Validation
returns `EnvironmentFactoryValidation`, and only an accepted validation reaches
the builder. There is no separate admission step and no factory protocol that a
job does not pass through.

**Why:** the separate admission step ran on no production path. Every entry
point called the loader directly, and the loader re-derived most of the same
checks, so the documented gate never fired and two checks —
`LOADER_REVISION_MISMATCH` and `UNSUPPORTED_REVISIONS` — existed only in the
copy that never ran. One call keeps the refusal before the backend starts,
removes the duplicate hash pass, and leaves one place to change.

**Rejected:** keeping the second admission step and passing a validation token
between two functions in the same process; deleting validation with the step,
which would let a changed file or an unknown builder load silently.

2026-10-31

### 09. The control tick is fixed and physics substeps under it

**Decided:** the mechanism and safety loop runs at a fixed `0.01 s` tick on
every backend, and the P0 backend substeps physics under it at no more than
`2 ms`, so MuJoCo takes five. The legacy Genesis scene keeps its three `3.33 ms`
substeps as a frozen reference.
The `2 ms` bound is a solver-stability limit for the passive mast, not a control
rate, and it never sets the mechanism, safety, or presentation cadence.

**Why:** the benchmark that justified MuJoCo already ran this design, with
`100 Hz` control over five `2 ms` substeps, and measured `4.5` to `15` times
real time with the brush in contact. Deriving the control rate from the solver
step would make the loop `500 Hz`, five times the design and five times anything
measured, and would re-derive the `30 Hz` presentation rule, the `10 Hz`
development diagnostic, the per-tick cost budget, and every safety freshness
bound for a saving well under `5 %` of wall time, because the substeps dominate
the cost.

**Rejected:** one rate at the physics step, with every cadence re-derived; a
per-backend measured control rate recorded in the revision set, which adds a
constant per backend before the first one exists.

2026-10-31

### 10. A scene is three files and the OpenUSD stage is self-contained

**Decided:** a scene is a manifest, an OpenUSD stage, and an OpenUSD stage
sidecar. There is no asset closure. The exported OpenUSD stage authors its
geometry and materials inline and references no file outside itself, so its own
bytes are the whole render input. Imported O7 and O8 assets are attached
through the specification's prepared entries, which the asset-store lock
manifest pins by content hash.

**Why:** the closure was empty in every registered scene, because the exporter
references no external file. Its schema, digest, verifier branch, and
`ASSET_CLOSURE_MISMATCH` therefore checked nothing, while the assets that can
change a review image were already pinned by a stronger mechanism, the
Git-tracked content-addressed lock manifest. A second, empty authority in front
of the first made a scene look more checked than it was.

**Rejected:** making the closure real for the O7 and O8 assets, which rebuilds
the lock manifest inside every scene and needs a resolver on every machine;
keeping the closure as an empty placeholder, which leaves a dead file and a
claim that is false.

2026-10-31

## Open questions

None.

## Resolved questions

- Does [05](#05-blender-is-one-optional-renderer-behind-the-render-contract)
  stand as its own entry? *Answered (owner, 2026-10-31):* yes, as-is. The
  optional renderer is a distinct choice from "Blender is not authoritative",
  and a later renderer can be swapped without reopening 01.
- Is [03](#03-mujoco-replaces-genesis-as-the-simulator-backend) one decision
  with consequences, or three entries? *Answered (owner, 2026-10-31):* one
  entry, as-is. The backend choice is the decision; URDF as the description
  source and renderer freedom are consequences of it, not separate choices.
- Is a review render allowed to come from the OpenUSD stage while physics is
  built from the scene specification? If the two builders drift, a review shows
  geometry the solver never created; does the sidecar parity check prove they
  agree, or should the review render the physics scene?
  *Answered (owner, 2026-10-31):* a review render may come from the OpenUSD
  stage; the bounds check per semantic id proves it shows the simulated
  geometry, and the review may also render the physics scene directly.
  [07](#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
  owns the answer.
- Genesis is frozen until the cleaning and navigation reruns pass, but those
  reruns need the articulated robot that does not exist. Do they happen on
  Genesis at all?
  *Answered (owner, 2026-10-31):* no. The robot is proven on MuJoCo, and the
  cleaning and navigation reruns are re-proven there; Genesis is deleted once
  the scene loading stage, the policy observation binding, and those reruns
  pass.
  [hardware ADR 09](../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)
  owns the mechanism answer.
